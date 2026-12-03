from __future__ import annotations

import argparse
import configparser
import shlex
import subprocess
import sys
import tarfile
import time
import uuid
from pathlib import Path

from common import (
    DEFAULT_CONFIG,
    EXPERIMENT_DIR,
    Settings,
    load_settings,
    require_programs,
    run,
    sha256_file,
    ssh,
)


def deploy(settings: Settings) -> None:
    require_programs("ssh", "scp")
    target_dir = EXPERIMENT_DIR / "target"
    remote_experiment = str(settings.remote_experiment_dir)
    remote_target = str(settings.remote_experiment_dir / "target")

    ssh(
        settings,
        f"mkdir -p {shlex.quote(remote_target)} "
        f"{shlex.quote(str(settings.remote_artifacts_dir))}",
    )
    for source in sorted(target_dir.iterdir()):
        if source.is_file():
            run(["scp", str(source), f"{settings.host_alias}:{remote_target}/"])
    ssh(settings, f"chmod +x {shlex.quote(remote_target)}/*.sh")
    print(f"Deployed target scripts to {settings.host_alias}:{remote_experiment}")


def parse_run_id(output: str) -> str:
    values = [
        line.removeprefix("RUN_ID=")
        for line in output.splitlines()
        if line.startswith("RUN_ID=")
    ]
    if len(values) != 1 or not values[0]:
        raise RuntimeError(
            f"Could not identify exactly one RUN_ID in remote output:\n{output}"
        )
    return values[0]


def verify_checksum(archive: Path, checksum_file: Path) -> None:
    fields = checksum_file.read_text(encoding="utf-8").strip().split()
    if len(fields) < 2:
        raise RuntimeError(f"Malformed checksum file: {checksum_file}")
    expected_hash = fields[0]
    expected_name = fields[-1].lstrip("*")
    if expected_name != archive.name:
        raise RuntimeError(
            f"Checksum names {expected_name}, but downloaded archive is {archive.name}"
        )
    actual_hash = sha256_file(archive)
    if actual_hash != expected_hash:
        raise RuntimeError(
            f"Archive checksum mismatch: expected={expected_hash} actual={actual_hash}"
        )


def safe_extract(archive: Path, destination: Path) -> None:
    if destination.exists() and any(destination.iterdir()):
        raise FileExistsError(
            f"Refusing to extract into nonempty directory: {destination}"
        )
    destination.mkdir(parents=True, exist_ok=True)
    destination_resolved = destination.resolve()

    with tarfile.open(archive, "r:gz") as tar:
        for member in tar.getmembers():
            member_path = (destination / member.name).resolve()
            if (
                destination_resolved not in member_path.parents
                and member_path != destination_resolved
            ):
                raise RuntimeError(f"Unsafe archive member path: {member.name}")
            if member.issym() or member.islnk():
                raise RuntimeError(f"Archive links are not permitted: {member.name}")
        tar.extractall(destination)


def read_remote_line(process: subprocess.Popen[str]) -> str:
    assert process.stdout is not None
    line = process.stdout.readline()
    if line == "":
        return_code = process.wait()
        raise RuntimeError(
            f"Remote capture session ended unexpectedly with exit code {return_code}"
        )
    line = line.rstrip("\r\n")
    print(f"[remote] {line}")
    return line


def expect_remote(process: subprocess.Popen[str], expected: str) -> None:
    actual = read_remote_line(process)
    if actual != expected:
        raise RuntimeError(
            f"Unexpected remote response: expected {expected!r}, received {actual!r}"
        )


def send_remote(process: subprocess.Popen[str], command: str) -> None:
    assert process.stdin is not None
    process.stdin.write(f"{command}\n")
    process.stdin.flush()


def capture_phase(
    process: subprocess.Popen[str],
    phase: str,
    instruction: str,
    settle_seconds: int,
) -> None:
    send_remote(process, f"START {phase}")
    expect_remote(process, f"OK START {phase}")

    input(f"\n{instruction}\nPress Enter after completing the action: ")
    send_remote(process, f"CONFIRM {phase}")
    expect_remote(process, f"OK CONFIRM {phase}")
    print(f"Continuing {phase} logging for {settle_seconds} seconds...")
    time.sleep(settle_seconds)

    send_remote(process, f"STOP {phase}")
    expect_remote(process, f"OK STOP {phase}")


def confirm_readiness() -> None:
    input(
        "\nConfirm the Ubuntu desktop is ready:\n"
        "- The RTX 3060 DisplayPort daisy chain is physically connected.\n"
        "- DP 1.2 is disabled on the first U2414H.\n"
        "- Netflix is open in the Ubuntu browser with thumbnails loaded.\n"
        "- Hover previews work, but the trigger has not been attempted yet.\n\n"
        "Press Enter to initialize the remote capture, or Ctrl+C to cancel: "
    )


def ask_flicker_observation() -> str:
    while True:
        answer = input("\nWas flickering observed during thumbnail hovering? [y/n]: ")
        normalized = answer.strip().lower()
        if normalized in {"y", "yes"}:
            return "yes"
        if normalized in {"n", "no"}:
            return "no"
        print("Please enter y or n.")


def run_remote_capture_session(settings: Settings, command: str) -> str:
    ssh_command = ["ssh", "-T", settings.host_alias, command]
    print(f"+ {subprocess.list2cmdline(ssh_command)}")
    process = subprocess.Popen(
        ssh_command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        bufsize=1,
    )

    try:
        ready = read_remote_line(process)
        if not ready.startswith("READY "):
            raise RuntimeError(f"Unexpected remote readiness response: {ready!r}")
        run_id = ready.removeprefix("READY ")
        if not run_id:
            raise RuntimeError("Remote capture session returned an empty run ID")

        send_remote(process, "READINESS confirmed")
        expect_remote(process, "OK READINESS confirmed")

        capture_phase(
            process,
            "enable_dp12",
            "Enable DP 1.2 on the first U2414H using its on-screen display, "
            "then wait for the daisy-chain topology to settle.",
            settings.settle_seconds,
        )
        capture_phase(
            process,
            "thumbnail_hover",
            "Hover over several Netflix thumbnails a few times to attempt to "
            "trigger the flicker.",
            settings.settle_seconds,
        )

        flicker_observed = ask_flicker_observation()
        send_remote(process, f"OBSERVED_FLICKER {flicker_observed}")
        expect_remote(process, f"OK OBSERVED_FLICKER {flicker_observed}")

        send_remote(process, "FINALIZE")
        expect_remote(process, "OK FINALIZE")
        assert process.stdin is not None
        process.stdin.close()
        return_code = process.wait()
        if return_code != 0:
            raise RuntimeError(
                f"Remote capture session exited with code {return_code}"
            )
        return run_id
    except BaseException:
        if process.poll() is None:
            try:
                send_remote(process, "ABORT")
            except (BrokenPipeError, OSError):
                pass
            if process.stdin is not None:
                process.stdin.close()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        raise


def run_end_to_end(settings: Settings) -> None:
    require_programs("ssh", "scp")
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise RuntimeError(
            "This experiment requires an interactive operator terminal and "
            "cannot run unattended."
        )
    confirm_readiness()
    deploy(settings)

    capture_script = settings.remote_experiment_dir / "target" / "capture.sh"
    result_file = (
        settings.remote_temporary_directory
        / f"u2414h-result-{uuid.uuid4().hex}.txt"
    )
    command = " ".join(
        [
            "bash",
            shlex.quote(str(capture_script)),
            "session",
            "--description",
            shlex.quote(settings.description),
            "--artifacts-root",
            shlex.quote(str(settings.remote_artifacts_dir)),
            "--result-file",
            shlex.quote(str(result_file)),
        ]
    )
    try:
        interactive_run_id = run_remote_capture_session(settings, command)
        result = ssh(
            settings,
            f"cat {shlex.quote(str(result_file))}",
            capture_output=True,
        )
        run_id = parse_run_id(result.stdout)
        if run_id != interactive_run_id:
            raise RuntimeError(
                "Remote result file RUN_ID does not match the interactive session"
            )
    finally:
        ssh(settings, f"rm -f -- {shlex.quote(str(result_file))}")

    local_artifacts = EXPERIMENT_DIR / "artifacts"
    local_artifacts.mkdir(parents=True, exist_ok=True)
    archive_name = f"{run_id}.tar.gz"
    checksum_name = f"{archive_name}.sha256"
    local_archive = local_artifacts / archive_name
    local_checksum = local_artifacts / checksum_name

    if local_archive.exists() or local_checksum.exists():
        raise FileExistsError(
            f"Refusing to overwrite an existing download for {run_id}"
        )

    remote_archive = settings.remote_artifacts_dir / archive_name
    remote_checksum = settings.remote_artifacts_dir / checksum_name
    run(["scp", f"{settings.host_alias}:{remote_archive}", str(local_archive)])
    run(["scp", f"{settings.host_alias}:{remote_checksum}", str(local_checksum)])

    verify_checksum(local_archive, local_checksum)
    extracted_dir = local_artifacts / run_id
    safe_extract(local_archive, extracted_dir)

    print("PASS: end-to-end capture, packaging, transfer, checksum, and extraction")
    print(f"Manually review: {extracted_dir}")
    print(f"Retained archive: {local_archive}")
    print(f"Retained checksum: {local_checksum}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Controller for the Ubuntu desktop DisplayPort MST capture"
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG,
        help=f"Machine-local INI file (default: {DEFAULT_CONFIG})",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("deploy")
    subparsers.add_parser("run-end-to-end")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    settings = load_settings(args.config.resolve())

    if args.command == "deploy":
        deploy(settings)
    elif args.command == "run-end-to-end":
        run_end_to_end(settings)
    else:
        raise AssertionError(args.command)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nCancelled; remote cleanup was requested.", file=sys.stderr)
        raise SystemExit(130)
    except (
        OSError,
        ValueError,
        RuntimeError,
        configparser.Error,
        subprocess.CalledProcessError,
    ) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
