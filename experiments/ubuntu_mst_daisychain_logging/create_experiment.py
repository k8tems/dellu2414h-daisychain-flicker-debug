"""Create a timestamped experiment from the latest experiment in this group."""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path


GROUP_DIR = Path(__file__).resolve().parent
EXPERIMENTS_DIR = GROUP_DIR.parent
INITIALIZER = EXPERIMENTS_DIR / "create_experiment.py"
TIMESTAMPED_EXPERIMENT = re.compile(
    r"^\d{4}-\d{2}-\d{2}_\d{6}_[a-z][a-z0-9]*(?:_[a-z0-9]+)*$"
)

COPY_FILES = (
    ".gitignore",
    "common.py",
    "controller.py",
    "transport_tests.py",
)
COPY_DIRECTORIES = (
    "config",
    "target",
)


def latest_source_experiment() -> Path:
    candidates = sorted(
        path
        for path in GROUP_DIR.iterdir()
        if path.is_dir() and TIMESTAMPED_EXPERIMENT.fullmatch(path.name)
    )
    if not candidates:
        raise FileNotFoundError(f"no source experiment exists in {GROUP_DIR}")
    return candidates[-1]


def create_scaffold(experiment_name: str) -> Path:
    result = subprocess.run(
        [
            sys.executable,
            str(INITIALIZER),
            GROUP_DIR.name,
            experiment_name,
        ],
        check=True,
        text=True,
        capture_output=True,
    )
    output_lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if not output_lines:
        raise RuntimeError("experiment initializer did not report its destination")

    destination = Path(output_lines[-1]).resolve()
    if destination.parent != GROUP_DIR.resolve():
        raise RuntimeError(f"initializer returned an unexpected destination: {destination}")
    return destination


def copy_implementation(source: Path, destination: Path) -> None:
    for name in COPY_FILES:
        shutil.copy2(source / name, destination / name)
    for name in COPY_DIRECTORIES:
        shutil.copytree(source / name, destination / name)


def update_plan(source: Path, destination: Path) -> None:
    plan_path = destination / "docs" / "plan.md"
    plan = plan_path.read_text(encoding="utf-8")
    source_name = source.relative_to(EXPERIMENTS_DIR).as_posix()

    plan = plan.replace(
        "## Source experiment\n\nNone.",
        f"## Source experiment\n\n`{source_name}`",
        1,
    )
    plan = plan.replace(
        "## Copied helpers\n\n"
        "No helper packages were copied.\n\n"
        "Review copied helper code and configuration schemas before use. Machine-local\n"
        "INI files are intentionally not copied; create them from the adjacent example\n"
        "files and keep them ignored.",
        "## Copied implementation\n\n"
        "The latest experiment's `common.py`, `controller.py`,\n"
        "`transport_tests.py`, `target/`, `.gitignore`, and `config/` were copied.\n"
        "The populated `config/connection.ini` remains machine-local and ignored;\n"
        "review its values before running this experiment.",
        1,
    )
    plan = plan.replace(
        "## Scripts and execution order\n\nNo scripts have been added yet.",
        "## Scripts and execution order\n\n"
        "Copied from the source experiment. Review and revise the controller, target\n"
        "scripts, configuration, and execution order for this experiment before use.",
        1,
    )
    plan_path.write_text(plan, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "experiment_name",
        help="lowercase snake_case name passed to experiments/create_experiment.py",
    )
    args = parser.parse_args()

    source = latest_source_experiment()
    destination = create_scaffold(args.experiment_name)
    try:
        copy_implementation(source, destination)
        update_plan(source, destination)
    except Exception:
        shutil.rmtree(destination)
        raise

    print(destination)


if __name__ == "__main__":
    main()
