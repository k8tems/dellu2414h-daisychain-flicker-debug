"""Smoke-test individual Windows collectors against the local system."""

import argparse
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from time import sleep

from src import display_state, etw, layout, nvidia
from src.utils import best_effort_snapshot, load_config, positive_seconds, require_admin, stamp, write_json


def utc_timestamp(value):
    try:
        result = datetime.fromisoformat(value)
        if result.utcoffset() != timedelta(0):
            raise ValueError
        return result.astimezone(UTC)
    except ValueError as error:
        raise argparse.ArgumentTypeError("Expected an ISO 8601 UTC timestamp.") from error


def create_output(collector):
    output = layout.create_run(layout.TEST_OUTPUT, f"check_{collector}")
    print(output, flush=True)
    return output


def check_snapshot(args):
    output = create_output(args.collector)
    result = best_effort_snapshot(args.read)
    write_json(output / "snapshot.json", {"when": stamp(), **result})
    if "error" in result:
        print(result["error"], file=sys.stderr)
        return 1
    return 0


def check_etw(args):
    require_admin()
    settings = load_config()["etw"]
    with etw.recording(create_output("etw"), settings):
        sleep(args.seconds)
    return 0


def check_event_logs(args):
    require_admin()
    if args.start_utc >= args.end_utc:
        raise ValueError("The Event Log start time must be earlier than the end time.")
    result = etw.export_event_logs(create_output("event-logs"), args.start_utc, args.end_utc)
    return int(any("error" in status for status in result["channels"].values()))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    checks = parser.add_subparsers(dest="collector", required=True)
    checks.add_parser("display-state").set_defaults(handler=check_snapshot, read=display_state.snapshot)
    checks.add_parser("nvidia").set_defaults(handler=check_snapshot, read=nvidia.snapshot_with_driver)

    trace = checks.add_parser("etw")
    trace.add_argument("--seconds", type=positive_seconds, default=5)
    trace.set_defaults(handler=check_etw)

    events = checks.add_parser("event-logs")
    events.add_argument("--start-utc", type=utc_timestamp, required=True)
    events.add_argument("--end-utc", type=utc_timestamp, required=True)
    events.set_defaults(handler=check_event_logs)

    args = parser.parse_args(argv)
    try:
        return args.handler(args)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        print(error, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
