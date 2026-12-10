"""Typed access to this experiment's machine-local Ghidra projects."""

from __future__ import annotations

import configparser
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, TypeAlias


GhidraProjectName: TypeAlias = Literal["firmware", "programmer"]
VALID_GHIDRA_PROJECT_NAMES = ("firmware", "programmer")
EXPERIMENT_DIR = Path(__file__).resolve().parent
CONFIG_PATH = EXPERIMENT_DIR / "ghidra_projects.ini"


@dataclass(frozen=True)
class GhidraProject:
    parent: Path
    name: str
    program_path: str | None

    @property
    def project_file(self) -> Path:
        return self.parent / f"{self.name}.gpr"

    @property
    def repository_directory(self) -> Path:
        return self.parent / f"{self.name}.rep"


def _required(config: configparser.ConfigParser, section: str, key: str) -> str:
    if not config.has_section(section):
        raise ValueError(f"missing [{section}] section in {CONFIG_PATH}")
    if not config.has_option(section, key):
        raise ValueError(f"missing {key!r} in [{section}] in {CONFIG_PATH}")
    value = config.get(section, key).strip()
    if not value:
        raise ValueError(f"empty {key!r} in [{section}] in {CONFIG_PATH}")
    return value


def get_ghidra_project(name: GhidraProjectName) -> GhidraProject:
    """Load and validate a configured local Ghidra project."""
    if name not in VALID_GHIDRA_PROJECT_NAMES:
        raise ValueError(
            f"unknown Ghidra project {name!r}; "
            f"expected one of {VALID_GHIDRA_PROJECT_NAMES}"
        )
    if not CONFIG_PATH.is_file():
        raise FileNotFoundError(
            f"missing local Ghidra configuration: {CONFIG_PATH}; "
            "copy ghidra_projects.example.ini and fill in local paths"
        )

    config = configparser.ConfigParser(interpolation=None)
    config.read(CONFIG_PATH, encoding="utf-8")
    parent = Path(_required(config, "ghidra", "project_parent")).expanduser()
    project = GhidraProject(
        parent=parent.resolve(),
        name=_required(config, name, "project_name"),
        program_path=config.get(name, "program_path", fallback="").strip() or None,
    )

    if not project.parent.is_dir():
        raise FileNotFoundError(
            f"Ghidra project parent does not exist: {project.parent}"
        )
    if not project.project_file.is_file():
        raise FileNotFoundError(
            f"Ghidra project marker does not exist: {project.project_file}"
        )
    if not project.repository_directory.is_dir():
        raise FileNotFoundError(
            "Ghidra project data directory does not exist: "
            f"{project.repository_directory}"
        )
    if project.program_path is not None and not project.program_path.startswith("/"):
        raise ValueError(
            f"program_path for [{name}] must start with '/': "
            f"{project.program_path!r}"
        )
    return project
