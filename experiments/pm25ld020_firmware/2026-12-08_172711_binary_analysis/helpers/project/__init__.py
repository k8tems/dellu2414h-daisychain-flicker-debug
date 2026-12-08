"""Experiment-local access to canonical project inputs and outputs."""

from .paths import (
    artifacts_directory,
    binwalk_path,
    pm25ld020_firmware_path,
    repository_root,
)

__all__ = [
    "artifacts_directory",
    "binwalk_path",
    "pm25ld020_firmware_path",
    "repository_root",
]
