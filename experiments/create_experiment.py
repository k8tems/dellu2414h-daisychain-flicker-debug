"""Create a timestamped, reproducible experiment scaffold."""

from __future__ import annotations

import argparse
import re
import shutil
from datetime import datetime
from pathlib import Path


EXPERIMENTS_DIR = Path(__file__).resolve().parent
SNAKE_CASE = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$")
TIMESTAMPED_EXPERIMENT = re.compile(
    r"^\d{4}-\d{2}-\d{2}_\d{6}_[a-z][a-z0-9]*(?:_[a-z0-9]+)*$"
)


def snake_case(value: str) -> str:
    if not SNAKE_CASE.fullmatch(value):
        raise argparse.ArgumentTypeError(
            f"{value!r} must be lowercase snake_case"
        )
    return value


def _latest_experiment(group_dir: Path) -> Path:
    candidates = sorted(
        path
        for path in group_dir.iterdir()
        if path.is_dir() and TIMESTAMPED_EXPERIMENT.fullmatch(path.name)
    )
    if not candidates:
        raise FileNotFoundError(
            f"no source experiment exists in group {group_dir.name!r}"
        )
    return candidates[-1]


def _resolve_source(group_dir: Path, configured: Path | None) -> Path:
    if configured is None:
        return _latest_experiment(group_dir)
    source = configured.expanduser()
    if not source.is_absolute():
        source = (EXPERIMENTS_DIR / source).resolve()
    else:
        source = source.resolve()
    if not source.is_dir():
        raise FileNotFoundError(f"source experiment does not exist: {source}")
    if not TIMESTAMPED_EXPERIMENT.fullmatch(source.name):
        raise ValueError(f"not a timestamped experiment directory: {source}")
    return source


def _is_machine_local_ini(path: Path) -> bool:
    if path.suffix.lower() != ".ini":
        return False
    example = path.with_name(f"{path.stem}.example.ini")
    return example.is_file()


def _ignore_helper_entries(directory: str, names: list[str]) -> set[str]:
    parent = Path(directory)
    ignored: set[str] = set()
    for name in names:
        path = parent / name
        if name == "__pycache__" or path.suffix.lower() in {".pyc", ".pyo"}:
            ignored.add(name)
        elif path.is_file() and _is_machine_local_ini(path):
            ignored.add(name)
    return ignored


def _copy_helpers(source: Path, destination: Path, names: list[str]) -> None:
    source_helpers = source / "helpers"
    if not source_helpers.is_dir():
        raise FileNotFoundError(f"source has no helpers directory: {source_helpers}")

    destination_helpers = destination / "helpers"
    destination_helpers.mkdir()
    source_init = source_helpers / "__init__.py"
    if source_init.is_file():
        shutil.copy2(source_init, destination_helpers / "__init__.py")
    else:
        (destination_helpers / "__init__.py").write_text("", encoding="utf-8")

    for name in names:
        source_package = source_helpers / name
        if not source_package.is_dir():
            raise FileNotFoundError(
                f"helper package {name!r} does not exist in {source}"
            )
        shutil.copytree(
            source_package,
            destination_helpers / name,
            ignore=_ignore_helper_entries,
        )


def _plan(
    group: str,
    name: str,
    source: Path | None,
    helpers: list[str],
) -> str:
    source_text = (
        f"`{source.relative_to(EXPERIMENTS_DIR).as_posix()}`"
        if source is not None
        else "None."
    )
    helper_text = (
        "\n".join(f"- `helpers/{helper}/`" for helper in helpers)
        if helpers
        else "No helper packages were copied."
    )
    title = name.replace("_", " ").title()
    return f"""# Plan: {title}

## Experiment identity

- Group: `{group}`
- Name: `{name}`

## Objective

Not defined yet.

## Hypotheses and acceptance criteria

Not defined yet.

## Canonical inputs

Not defined yet.

## Source experiment

{source_text}

## Copied helpers

{helper_text}

Review copied helper code and configuration schemas before use. Machine-local
INI files are intentionally not copied; create them from the adjacent example
files and keep them ignored.

## Scripts and execution order

No scripts have been added yet.

## Environment requirements

Not defined yet.

## Expected outputs

Generated reports, logs, extracted files, intermediate files, and snapshots
must be written under `artifacts/`.

"""


def create_experiment(
    group: str,
    name: str,
    *,
    copy_helpers: list[str],
    source_experiment: Path | None,
) -> Path:
    group_dir = EXPERIMENTS_DIR / group
    group_dir.mkdir(parents=True, exist_ok=True)

    source: Path | None = None
    if copy_helpers:
        source = _resolve_source(group_dir, source_experiment)
    elif source_experiment is not None:
        raise ValueError("--source-experiment requires at least one --copy-helper")

    timestamp = datetime.now().astimezone().strftime("%Y-%m-%d_%H%M%S")
    destination = group_dir / f"{timestamp}_{name}"
    if destination.exists():
        raise FileExistsError(f"experiment already exists: {destination}")

    destination.mkdir()
    try:
        artifacts = destination / "artifacts"
        artifacts.mkdir()
        (artifacts / ".gitkeep").write_text("", encoding="utf-8")
        docs = destination / "docs"
        docs.mkdir()
        if source is not None:
            _copy_helpers(source, destination, copy_helpers)
        (docs / "plan.md").write_text(
            _plan(group, name, source, copy_helpers),
            encoding="utf-8",
        )
    except Exception:
        shutil.rmtree(destination)
        raise
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", type=snake_case)
    parser.add_argument("experiment_name", type=snake_case)
    parser.add_argument(
        "--copy-helper",
        action="append",
        default=[],
        metavar="PACKAGE",
        type=snake_case,
        help=(
            "copy a named package from the source experiment; repeat for "
            "multiple packages"
        ),
    )
    parser.add_argument(
        "--source-experiment",
        type=Path,
        help=(
            "source experiment path, relative to experiments/ or absolute; "
            "defaults to the latest experiment in the group"
        ),
    )
    args = parser.parse_args()
    helpers = list(dict.fromkeys(args.copy_helper))
    destination = create_experiment(
        args.group,
        args.experiment_name,
        copy_helpers=helpers,
        source_experiment=args.source_experiment,
    )
    print(destination)


if __name__ == "__main__":
    main()
