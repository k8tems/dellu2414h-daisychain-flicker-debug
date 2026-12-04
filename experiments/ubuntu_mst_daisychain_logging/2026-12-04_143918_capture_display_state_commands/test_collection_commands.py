"""Capture real command samples for later contract review."""

from __future__ import annotations

import argparse
import configparser
import json
import sys
from datetime import datetime
from pathlib import Path

from collection_commands import collect_command_outputs
from common import DEFAULT_CONFIG, EXPERIMENT_DIR, load_settings


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=False)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()

    settings = load_settings(args.config.resolve())
    timestamp = datetime.now().astimezone().strftime("%Y-%m-%d_%H%M%S_%f%z")
    output_dir = (
        EXPERIMENT_DIR / "artifacts" / f"{timestamp}_test_collection_commands"
    )
    output_path = output_dir / "results.json"
    write_json(output_path, collect_command_outputs(settings))
    print(output_path)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, configparser.Error) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)

