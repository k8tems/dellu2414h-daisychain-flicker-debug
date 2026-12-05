"""Collect a raw ETW session for each operator-driven display action."""

import argparse
import ctypes
import platform
import subprocess
import sys
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import sleep

import yaml

from . import annotations, display_state, etw, layout, nvidia, polling
from .utils import ROOT, load_config, require_admin, stamp, utc_now, write_json

F8, F9 = 0x77, 0x78


def wait_key(key):
    """Require a fresh key press on the interactive Windows desktop."""
    state = ctypes.windll.user32.GetAsyncKeyState
    state.argtypes = [ctypes.c_int]
    state.restype = ctypes.c_short
    while state(key) & 0x8000:
        sleep(0.01)
    while not state(key) & 0x8000:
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
    print(f"Say the step ID for the camera and press F8 immediately before you {instruction}.", flush=True)
    wait_key(F8)
    write_json(output / "action_marker.json", {"marker": stamp(), "source": "operator_f8"})
    print("Action marked. Keep recording through the observation window.", flush=True)
    sleep(settings["post_action_seconds"])
    print("Press F9 once observations or recovery are complete.", flush=True)
    wait_key(F9)


@contextmanager
def step_recording(output, settings):
    timing = settings["timing"]
    intervals = {source: timing[f"{source}_interval_ms"] for source in polling.SOURCES}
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
            observe(output, instruction, settings["timing"])
        result["status"] = "completed"
    except Exception as error:
        result["error"] = str(error)
        print(f"{output.name}: {error}", file=sys.stderr)
    finally:
        result["ended"] = stamp()
        write_json(output / "step.json", result)
    return output, result


def best_effort_snapshot(read):
    try:
        return {"sample": read()}
    except Exception as error:
        return {"error": str(error)}


def read_nvidia(include_driver=False):
    with nvidia.sampler() as instance:
        data = instance.snapshot()
        if include_driver:
            data["driver"] = instance.driver()
        return data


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
        write_json(run / "initial_nvidia.json", best_effort_snapshot(lambda: read_nvidia(True)))
        _, enable = capture_step(run, entries, "dp12_enable", "confirm DP 1.2 enable", settings)
        if enable["status"] == "completed":
            while ask("Capture another hover or finish [hover/done]? ", ("hover", "done")) == "hover":
                _, hover = capture_step(run, entries, "thumbnail", "hover over the thumbnail", settings)
                if hover["status"] != "completed":
                    break
    except (KeyboardInterrupt, EOFError) as error:
        metadata["failures"].append(f"Capture interrupted: {type(error).__name__}")
    finally:
        try:
            output, disable = capture_step(
                run, entries, "dp12_disable", "attempt DP 1.2 disable", settings
            )
            if disable["status"] != "completed" and not (output / "action_marker.json").exists():
                print("The disable capture failed. Attempt DP 1.2 disable now.", flush=True)
            disable["disable_confirmed"] = ask("DP 1.2 disabled [yes/no/unknown]? ", ("yes", "no", "unknown"))
            disable["picture_returned"] = ask("Picture returned [yes/no/unknown]? ", ("yes", "no", "unknown"))
            write_json(output / "step.json", disable)
        except (Exception, KeyboardInterrupt) as error:
            metadata["failures"].append(f"Disable phase: {str(error) or type(error).__name__}")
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


def parse_utc(value):
    try:
        result = datetime.fromisoformat(value)
        if result.utcoffset() != timedelta(0):
            raise ValueError
        return result.astimezone(UTC)
    except ValueError as error:
        raise argparse.ArgumentTypeError("Expected an ISO 8601 UTC timestamp.") from error


def positive_seconds(value):
    result = float(value)
    if not 0 < result < float("inf"):
        raise argparse.ArgumentTypeError("Expected a finite positive duration.")
    return result


def check(args, settings):
    if args.collector in ("etw", "event-logs"):
        require_admin()
    if args.collector == "event-logs" and args.start_utc >= args.end_utc:
        raise ValueError("The Event Log start time must be earlier than the end time.")
    output = layout.create_run(layout.TEST_OUTPUT, f"check_{args.collector}")
    print(output)
    if args.collector == "etw":
        with etw.recording(output, settings["etw"]):
            sleep(args.seconds)
    elif args.collector == "event-logs":
        result = etw.export_event_logs(output, args.start_utc, args.end_utc)
        return int(any("error" in status for status in result["channels"].values()))
    else:
        callback = display_state.snapshot if args.collector == "display-state" else lambda: read_nvidia(True)
        result = best_effort_snapshot(callback)
        write_json(output / "snapshot.json", {"when": stamp(), **result})
        if "error" in result:
            print(result["error"], file=sys.stderr)
            return 1
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    collect = subs.add_parser("capture")
    collect.add_argument("--dpout", required=True, choices=("connected", "disconnected"))
    checks = subs.add_parser("check").add_subparsers(dest="collector", required=True)
    checks.add_parser("display-state")
    checks.add_parser("nvidia")
    trace_check = checks.add_parser("etw")
    trace_check.add_argument("--seconds", type=positive_seconds, default=5)
    events = checks.add_parser("event-logs")
    events.add_argument("--start-utc", type=parse_utc, required=True)
    events.add_argument("--end-utc", type=parse_utc, required=True)
    validator = subs.add_parser("validate-annotations")
    validator.add_argument("run_directory", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "validate-annotations":
            count = annotations.validate(args.run_directory)
            print(f"Validated {count} step annotations.")
            return 0
        settings = load_config()
        return capture(args.dpout, settings) if args.command == "capture" else check(args, settings)
    except (OSError, RuntimeError, ValueError, EOFError, subprocess.SubprocessError, yaml.YAMLError) as error:
        print(error, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
