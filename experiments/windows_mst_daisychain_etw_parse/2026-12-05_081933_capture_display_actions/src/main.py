"""Collect a raw ETW session for each operator-driven display action."""

import argparse
import ctypes
import platform
import subprocess
import sys
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path
from time import sleep

import yaml

from . import annotations, display_state, etw, layout, nvidia, polling
from .utils import ROOT, best_effort_snapshot, load_config, require_admin, stamp, utc_now, write_json

F8, F9 = 0x77, 0x78


def wait_key(*keys):
    """Return the next fresh press of one of the given keys."""
    state = ctypes.windll.user32.GetAsyncKeyState
    state.argtypes = [ctypes.c_int]
    state.restype = ctypes.c_short
    while any(state(key) & 0x8000 for key in keys):
        sleep(0.01)
    while True:
        for key in keys:
            if state(key) & 0x8000:
                return key
        sleep(0.01)


def ask(text, choices):
    while True:
        answer = input(text).strip().lower()
        if answer in choices:
            return answer
        print(f"Choose {' / '.join(choices)}.")


def observe(output, instruction, settings):
    print("Recording baseline.", flush=True)
    sleep(settings["pre_action_seconds"])
    if instruction is None:
        cue = stamp()
        print("Hover now.", flush=True)
        write_json(output / "action_marker.json", {"marker": cue, "source": "hover_cue"})
        sleep(settings["post_action_seconds"])
        print("F8: save and start another hover. F9: save and finish hovers.", flush=True)
        return wait_key(F8, F9) == F8

    print(f"Press F8 immediately before you {instruction}.", flush=True)
    wait_key(F8)
    write_json(output / "action_marker.json", {"marker": stamp(), "source": "operator_f8"})
    print("Action marked. The capture will save automatically.", flush=True)
    sleep(settings["post_action_seconds"])


@contextmanager
def step_recording(output, settings):
    timing = settings["timing"]
    intervals = {
        "display_state": timing["display_interval_ms"],
        "nvidia": timing["nvidia_interval_ms"],
    }
    polling_status = {}
    try:
        with etw.recording(output, settings["etw"]):
            with polling.workers(output, intervals) as polling_status:
                yield
    finally:
        write_json(output / "polling_status.json", polling_status)


def capture_step(run, entries, action, instruction, settings):
    output = layout.create_step(run, len(entries), action)
    print(f"Step: {output.name}", flush=True)
    result = {"step": output.name, "started": stamp(), "status": "incomplete"}
    entries.append(result)
    try:
        with step_recording(output, settings):
            next_hover = observe(output, instruction, settings["timing"])
        if action == "thumbnail":
            result["next_hover"] = next_hover
        result["status"] = "completed"
    except Exception as error:
        result["error"] = str(error)
        print(f"{output.name}: {error}", file=sys.stderr)
    finally:
        result["ended"] = stamp()
        write_json(output / "step.json", result)
    return result


def capture_actions(run, entries, settings):
    enable = capture_step(run, entries, "dp12_enable", "confirm DP 1.2 enable", settings)
    if enable["status"] != "completed":
        return

    print("F8: start the first hover. F9: skip to DP 1.2 disable.", flush=True)
    next_hover = wait_key(F8, F9) == F8
    while next_hover:
        hover = capture_step(run, entries, "thumbnail", None, settings)
        if hover["status"] != "completed":
            return
        next_hover = hover["next_hover"]

    capture_step(run, entries, "dp12_disable", "attempt DP 1.2 disable", settings)


def capture(dpout, settings):
    require_admin()
    ask("Confirm DP 1.2 is disabled and the starting topology is ready [ready]: ", ("ready",))
    run = layout.create_run(ROOT / "artifacts", f"dpout_{dpout}")
    print(f"Run: {run}", flush=True)
    started = utc_now()
    entries = []
    metadata = {
        "started_utc": started.isoformat(), "initial_dp12": "operator_confirmed_disabled",
        "initial_dpout": dpout, "windows_build": platform.version(),
        "settings": settings, "steps": entries, "failures": [],
    }
    write_json(run / "run.json", metadata)
    try:
        write_json(run / "initial_display_state.json", best_effort_snapshot(display_state.snapshot))
        write_json(run / "initial_nvidia.json", best_effort_snapshot(nvidia.snapshot_with_driver))
        capture_actions(run, entries, settings)
    except (KeyboardInterrupt, EOFError) as error:
        metadata["failures"].append(f"Capture interrupted: {type(error).__name__}")
    finally:
        ended = utc_now()
        margin = timedelta(seconds=settings["timing"]["event_log_margin_seconds"])
        metadata["ended_utc"] = ended.isoformat()
        write_json(run / "run.json", metadata)
        annotations.create(run, (entry["step"] for entry in entries))
        # Wait out the post-run margin so delayed Event Log entries can arrive before export.
        sleep(margin.total_seconds())
        event_dir = layout.SHARED_CAPTURE / run.name / "event_logs"
        metadata["event_logs"] = etw.export_event_logs(event_dir, started - margin, ended + margin)
        write_json(run / "run.json", metadata)
    if metadata["failures"] or any(entry["status"] != "completed" for entry in entries):
        return 1
    return int(any("error" in status for status in metadata["event_logs"]["channels"].values()))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    collect = subs.add_parser("capture")
    collect.add_argument("--dpout", required=True, choices=("connected", "disconnected"))
    validator = subs.add_parser("validate-annotations")
    validator.add_argument("run_directory", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "validate-annotations":
            count = annotations.validate(args.run_directory)
            print(f"Validated {count} step annotations.")
            return 0
        return capture(args.dpout, load_config())
    except (OSError, RuntimeError, ValueError, EOFError, subprocess.SubprocessError, yaml.YAMLError) as error:
        print(error, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
