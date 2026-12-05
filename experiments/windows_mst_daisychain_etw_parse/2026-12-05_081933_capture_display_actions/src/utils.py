"""Shared timestamps, command execution, and capture configuration."""

import argparse
import ctypes
import json
import subprocess
import tomllib
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter_ns, time_ns

ROOT = Path(__file__).resolve().parents[1]
GROUP = ROOT.parent


def utc_now():
    return datetime.now(UTC)


def stamp():
    counter = perf_counter_ns()
    wall = time_ns()
    return {
        "monotonic_ns": counter,
        "utc_unix_ns": wall,
        "utc": datetime.fromtimestamp(wall // 1_000_000_000, UTC).isoformat(
            timespec="seconds"
        ).replace("+00:00", f".{wall % 1_000_000_000:09d}Z"),
    }


def write_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def run_command(args, timeout=30):
    result = subprocess.run(
        args, capture_output=True, text=True, errors="replace", timeout=timeout, check=False
    )
    if result.returncode:
        raise RuntimeError(f"{args[:3]} exited {result.returncode}: {result.stderr or result.stdout}")
    return result.stdout


def require_admin():
    if not ctypes.windll.shell32.IsUserAnAdmin():
        raise PermissionError("Rerun this command from an elevated Windows terminal.")


def positive_seconds(value):
    result = float(value)
    if not 0 < result < float("inf"):
        raise argparse.ArgumentTypeError("Expected a finite positive duration.")
    return result


def best_effort_snapshot(read):
    try:
        return {"sample": read()}
    except Exception as error:
        return {"error": str(error)}


def load_config(path=ROOT / "capture.toml"):
    with path.open("rb") as stream:
        return tomllib.load(stream)
