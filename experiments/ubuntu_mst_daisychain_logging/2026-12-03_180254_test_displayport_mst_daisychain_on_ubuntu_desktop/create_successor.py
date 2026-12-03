"""Create a timestamped successor from this experiment."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


SOURCE_EXPERIMENT = Path(__file__).resolve().parent
GROUP_DIR = SOURCE_EXPERIMENT.parent
EXPERIMENTS_DIR = GROUP_DIR.parent
INITIALIZER = EXPERIMENTS_DIR / "create_experiment.py"

COPY_FILES = (
    ".gitignore",
    "common.py",
    "controller.py",
    "create_successor.py",
    "transport_tests.py",
)
COPY_DIRECTORIES = (
    "config",
    "target",
)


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


def copy_implementation(destination: Path) -> None:
    for name in COPY_FILES:
        shutil.copy2(SOURCE_EXPERIMENT / name, destination / name)
    for name in COPY_DIRECTORIES:
        shutil.copytree(SOURCE_EXPERIMENT / name, destination / name)


def update_plan(destination: Path) -> None:
    plan_path = destination / "docs" / "plan.md"
    plan = plan_path.read_text(encoding="utf-8")
    source_name = SOURCE_EXPERIMENT.relative_to(EXPERIMENTS_DIR).as_posix()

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
        "The source experiment's `common.py`, `controller.py`,\n"
        "`create_successor.py`, `transport_tests.py`, `target/`, `.gitignore`, and\n"
        "`config/` were copied. The populated `config/connection.ini` remains\n"
        "machine-local and ignored; review its values before running this experiment.",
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

    destination = create_scaffold(args.experiment_name)
    try:
        copy_implementation(destination)
        update_plan(destination)
    except Exception:
        shutil.rmtree(destination)
        raise

    print(destination)


if __name__ == "__main__":
    main()
