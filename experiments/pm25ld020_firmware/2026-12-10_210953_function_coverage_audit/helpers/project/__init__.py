"""Experiment-local access to canonical project inputs and outputs."""

from .paths import (
    artifacts_directory,
    repository_root,
    xtw100_firmware_path,
)

__all__ = [
    "artifacts_directory",
    "repository_root",
    "xtw100_firmware_path",
]
