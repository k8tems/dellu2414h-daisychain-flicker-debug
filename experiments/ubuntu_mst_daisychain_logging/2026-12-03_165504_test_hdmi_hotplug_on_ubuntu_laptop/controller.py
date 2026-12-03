from __future__ import annotations

import argparse
import configparser
import hashlib
import os
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path, PurePosixPath


EXPERIMENT_DIR = Path(__file__).resolve().parent
DEFAULT_CONFIG = EXPERIMENT_DIR / "config" / "connection.ini"


@dataclass(frozen=True)
class Settings:
    host_alias: str
    remote_group_root: PurePosixPath
    remote_temporary_directory: PurePosixPath
    settle_seconds: int
    description: str

    @property
    def remote_experiment_dir(self) -> PurePosixPath:
        return self.remote_group_root / EXPERIMENT_DIR.name

    @property
    def remote_artifacts_dir(self) -> PurePosixPath:
        return self.remote_experiment_dir / "artifacts"


def load_settings(path: Path) -> Settings:
    parser = configparser.ConfigParser()
    if not parser.read(path, encoding="utf-8"):
        example = EXPERIMENT_DIR / "config" / "connection.example.ini"
        raise FileNotFoundError(
            f"Missing configuration: {path}\n"
            f"Copy {example} to {path} and edit the machine-local values."
        )

    settings = Settings(
        host_alias=parser.get("ssh", "host_alias").strip(),
        remote_group_root=PurePosixPath(parser.get("remote", "group_root").strip()),
        remote_temporary_directory=PurePosixPath(
            parser.get("remote", "temporary_directory").strip()
        ),
        settle_seconds=parser.getint("end_to_end", "settle_seconds"),
        description=parser.get("end_to_end", "description").strip(),
    )

    if not settings.host_alias:
        raise ValueError("ssh.host_alias must not be empty")
    if not settings.remote_group_root.is_absolute():
        raise ValueError("remote.group_root must be an absolute POSIX path")
    if not settings.remote_temporary_directory.is_absolute():
        raise ValueError("remote.temporary_directory must be an absolute POSIX path")
    if settings.settle_seconds < 1:
        raise ValueError("end_to_end.settle_seconds must be positive")
    if not is_description(settings.description):
        raise ValueError(
            "end_to_end.description must use lowercase letters, numbers, and single underscores"
        )
    return settings


def is_description(value: str) -> bool:
    return re.fullmatch(r"[a-z0-9]+(?:_[a-z0-9]+)*", value) is not None


def require_programs(*names: str) -> None:
    missing = [name for name in names if shutil.which(name) is None]
    if missing:
        raise RuntimeError(f"Required local programs not found: {', '.join(missing)}")


def run(command: list[str], *, capture_output: bool = False) -> subprocess.CompletedProcess[str]:
    display = subprocess.list2cmdline(command)
    print(f"+ {display}")
    return subprocess.run(
        command,
        check=True,
        text=True,
        capture_output=capture_output,
    )


def ssh(settings: Settings, remote_command: str, *, capture_output: bool = False):
    return run(
        ["ssh", settings.host_alias, remote_command],
        capture_output=capture_output,
    )


def ssh_interactive(settings: Settings, remote_command: str) -> None:
    run(["ssh", "-tt", settings.host_alias, remote_command])


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def test_login(settings: Settings) -> None:
    marker = f"u2414h-login-{uuid.uuid4().hex}"
    result = ssh(settings, f"printf '%s\\n' {shlex.quote(marker)}", capture_output=True)
    if result.stdout.strip() != marker:
        raise RuntimeError("SSH login test returned an unexpected marker")
    print("PASS: SSH login")


def test_upload(settings: Settings) -> None:
    require_programs("ssh", "scp")
    token = uuid.uuid4().hex
    remote_path = settings.remote_temporary_directory / f"u2414h-upload-{token}.bin"

    with tempfile.TemporaryDirectory(prefix="u2414h-upload-") as temp_dir:
        local_path = Path(temp_dir) / "upload.bin"
        local_path.write_bytes(os.urandom(4096))
        expected = sha256_file(local_path)
        try:
            run(["scp", str(local_path), f"{settings.host_alias}:{remote_path}"])
            result = ssh(
                settings,
                f"sha256sum {shlex.quote(str(remote_path))}",
                capture_output=True,
            )
            remote_hash = result.stdout.split()[0]
            if remote_hash != expected:
                raise RuntimeError(
                    f"Upload hash mismatch: local={expected} remote={remote_hash}"
                )
        finally:
            ssh(settings, f"rm -f -- {shlex.quote(str(remote_path))}")
    print("PASS: SCP upload and remote hash verification")


def test_download(settings: Settings) -> None:
    require_programs("ssh", "scp")
    token = uuid.uuid4().hex
    remote_path = settings.remote_temporary_directory / f"u2414h-download-{token}.bin"

    with tempfile.TemporaryDirectory(prefix="u2414h-download-") as temp_dir:
        local_path = Path(temp_dir) / "download.bin"
        try:
            create_result = ssh(
                settings,
                " && ".join(
                    [
                        f"head -c 4096 /dev/urandom > {shlex.quote(str(remote_path))}",
                        f"sha256sum {shlex.quote(str(remote_path))}",
                    ]
                ),
                capture_output=True,
            )
            remote_hash = create_result.stdout.split()[0]
            run(["scp", f"{settings.host_alias}:{remote_path}", str(local_path)])
            downloaded_hash = sha256_file(local_path)
            if downloaded_hash != remote_hash:
                raise RuntimeError(
                    f"Download hash mismatch: remote={remote_hash} local={downloaded_hash}"
                )
        finally:
            ssh(settings, f"rm -f -- {shlex.quote(str(remote_path))}")
    print("PASS: SCP download and local hash verification")


def deploy(settings: Settings) -> None:
    require_programs("ssh", "scp")
    target_dir = EXPERIMENT_DIR / "target"
    remote_experiment = str(settings.remote_experiment_dir)
    remote_target = str(settings.remote_experiment_dir / "target")

    ssh(
        settings,
        f"mkdir -p {shlex.quote(remote_target)} {shlex.quote(str(settings.remote_artifacts_dir))}",
    )
    for source in sorted(target_dir.iterdir()):
        if source.is_file():
            run(["scp", str(source), f"{settings.host_alias}:{remote_target}/"])
    ssh(settings, f"chmod +x {shlex.quote(remote_target)}/*.sh")
    print(f"Deployed target scripts to {settings.host_alias}:{remote_experiment}")


def parse_run_id(output: str) -> str:
    values = [line.removeprefix("RUN_ID=") for line in output.splitlines() if line.startswith("RUN_ID=")]
    if len(values) != 1 or not values[0]:
        raise RuntimeError(f"Could not identify exactly one RUN_ID in remote output:\n{output}")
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
        raise FileExistsError(f"Refusing to extract into nonempty directory: {destination}")
    destination.mkdir(parents=True, exist_ok=True)
    destination_resolved = destination.resolve()

    with tarfile.open(archive, "r:gz") as tar:
        for member in tar.getmembers():
            member_path = (destination / member.name).resolve()
            if destination_resolved not in member_path.parents and member_path != destination_resolved:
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
    result_file = settings.remote_temporary_directory / f"u2414h-result-{uuid.uuid4().hex}.txt"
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
        raise FileExistsError(f"Refusing to overwrite an existing download for {run_id}")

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
    for command in (
        "test-login",
        "test-upload",
        "test-download",
        "test-transport",
        "deploy",
        "run-end-to-end",
    ):
        subparsers.add_parser(command)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    settings = load_settings(args.config.resolve())

    if args.command == "test-login":
        test_login(settings)
    elif args.command == "test-upload":
        test_upload(settings)
    elif args.command == "test-download":
        test_download(settings)
    elif args.command == "test-transport":
        test_login(settings)
        test_upload(settings)
        test_download(settings)
    elif args.command == "deploy":
        deploy(settings)
    elif args.command == "run-end-to-end":
        run_end_to_end(settings)
    else:
        raise AssertionError(args.command)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError, configparser.Error, subprocess.CalledProcessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
