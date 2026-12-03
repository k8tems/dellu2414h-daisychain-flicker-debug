from __future__ import annotations

import configparser
import hashlib
import re
import shutil
import subprocess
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
            "end_to_end.description must use lowercase letters, numbers, and "
            "single underscores"
        )
    return settings


def is_description(value: str) -> bool:
    return re.fullmatch(r"[a-z0-9]+(?:_[a-z0-9]+)*", value) is not None


def require_programs(*names: str) -> None:
    missing = [name for name in names if shutil.which(name) is None]
    if missing:
        raise RuntimeError(f"Required local programs not found: {', '.join(missing)}")


def run(
    command: list[str], *, capture_output: bool = False
) -> subprocess.CompletedProcess[str]:
    display = subprocess.list2cmdline(command)
    print(f"+ {display}")
    return subprocess.run(
        command,
        check=True,
        text=True,
        capture_output=capture_output,
    )


def ssh(
    settings: Settings, remote_command: str, *, capture_output: bool = False
) -> subprocess.CompletedProcess[str]:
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
