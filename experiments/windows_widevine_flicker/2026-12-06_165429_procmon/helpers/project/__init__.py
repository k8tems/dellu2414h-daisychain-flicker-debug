"""Experiment-local access to canonical project inputs and outputs."""

from .paths import (
    artifacts_directory,
    repository_root,
    widevine_dll_path,
)

__all__ = [
    "artifacts_directory",
    "repository_root",
    "widevine_dll_path",
]
