from __future__ import annotations

import argparse
import configparser
import shlex
import subprocess
import sys
import tarfile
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
    ssh_interactive,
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


def run_end_to_end(settings: Settings) -> None:
    require_programs("ssh", "scp")
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise RuntimeError(
            "This experiment requires an interactive operator terminal and "
            "cannot run unattended."
        )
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
            "run",
            "--description",
            shlex.quote(settings.description),
            "--artifacts-root",
            shlex.quote(str(settings.remote_artifacts_dir)),
            "--settle-seconds",
            str(settings.settle_seconds),
            "--result-file",
            shlex.quote(str(result_file)),
        ]
    )
    try:
        ssh_interactive(settings, command)
        result = ssh(
            settings,
            f"cat {shlex.quote(str(result_file))}",
            capture_output=True,
        )
        run_id = parse_run_id(result.stdout)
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
        description="Controller for the Ubuntu laptop HDMI hotplug capture"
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
    except (
        OSError,
        ValueError,
        RuntimeError,
        configparser.Error,
        subprocess.CalledProcessError,
    ) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
