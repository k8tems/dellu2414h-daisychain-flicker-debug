"""Capture start and end display state around one or more operator blocks."""

from __future__ import annotations

import argparse
import configparser
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from collection_commands import collect_command_outputs
from common import DEFAULT_CONFIG, EXPERIMENT_DIR, load_settings


def valid_block_name(value: str) -> str:
    if re.fullmatch(r"[a-z0-9]+(?:_[a-z0-9]+)*", value) is None:
        raise argparse.ArgumentTypeError(
            "block names must use lowercase letters, numbers, and single underscores"
        )
    return value


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def capture_snapshot(settings, path: Path) -> None:
    print(f"Collecting {path.parent.name}/{path.stem} state...")
    write_json(path, collect_command_outputs(settings))


def run_blocks(settings, blocks: list[str]) -> Path:
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise RuntimeError("Block capture requires an interactive terminal")

    timestamp = datetime.now().astimezone().strftime("%Y-%m-%d_%H%M%S_%f%z")
    run_dir = EXPERIMENT_DIR / "artifacts" / f"{timestamp}_block_snapshots"
    if run_dir.exists():
        raise FileExistsError(f"Refusing to reuse run directory: {run_dir}")

    for block in blocks:
        block_dir = run_dir / block
        capture_snapshot(settings, block_dir / "start.json")
        input(
            f"\nPerform the {block!r} action. "
            "Press Enter after completing the action: "
        )
        if settings.settle_seconds:
            print(
                f"Waiting {settings.settle_seconds} seconds for the resulting "
                "state to settle..."
            )
            time.sleep(settings.settle_seconds)
        capture_snapshot(settings, block_dir / "end.json")

    print(run_dir)
    return run_dir


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    subparsers = parser.add_subparsers(dest="command", required=True)
    run_parser = subparsers.add_parser("run")
    run_parser.add_argument(
        "--block",
        action="append",
        type=valid_block_name,
        required=True,
        help="Block name; repeat to capture multiple blocks in order",
    )
    args = parser.parse_args()

    settings = load_settings(args.config.resolve())
    if args.command == "run":
        run_blocks(settings, args.block)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nCancelled.", file=sys.stderr)
        raise SystemExit(130)
    except (OSError, ValueError, RuntimeError, configparser.Error) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)

