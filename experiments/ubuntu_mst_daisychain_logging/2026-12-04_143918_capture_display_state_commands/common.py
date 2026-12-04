from __future__ import annotations

import configparser
from dataclasses import dataclass
from pathlib import Path


EXPERIMENT_DIR = Path(__file__).resolve().parent
DEFAULT_CONFIG = EXPERIMENT_DIR / "config" / "connection.ini"


@dataclass(frozen=True)
class Settings:
    host_alias: str
    command_timeout_seconds: float
    settle_seconds: int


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
        command_timeout_seconds=parser.getfloat(
            "collection", "command_timeout_seconds"
        ),
        settle_seconds=parser.getint("controller", "settle_seconds"),
    )
    if not settings.host_alias:
        raise ValueError("ssh.host_alias must not be empty")
    if settings.command_timeout_seconds <= 0:
        raise ValueError("collection.command_timeout_seconds must be positive")
    if settings.settle_seconds < 0:
        raise ValueError("controller.settle_seconds must not be negative")
    return settings

