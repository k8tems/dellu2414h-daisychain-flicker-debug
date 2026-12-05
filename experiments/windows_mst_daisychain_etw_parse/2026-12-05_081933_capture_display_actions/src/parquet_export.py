"""Decode a completed run's ETLs into provider Parquet files."""

import argparse
import json
import re
import sys
from contextlib import ExitStack
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as XML

import pyarrow as pa
import pyarrow.parquet as pq

from . import commands, layout
from .annotations import STEP
from .utils import run_command, write_json

PROVIDERS = {
    "Microsoft-Windows-DxgKrnl": "dxgkrnl",
    "Microsoft-Windows-Dwm-Core": "dwm_core",
}
PROVIDER_GUIDS = {
    "802ec45a-1e99-4b83-9920-87c98277ba9d": "Microsoft-Windows-DxgKrnl",
    "9e9bba3c-2e38-40cb-99f4-9e8281425164": "Microsoft-Windows-Dwm-Core",
}
SCHEMA = pa.schema([
    ("timestamp_utc", pa.timestamp("ns", tz="UTC")),
    ("decoder_timestamp", pa.string()),
    ("event_id", pa.uint32()),
    ("version", pa.uint16()),
    ("task", pa.uint16()),
    ("opcode", pa.uint16()),
    ("level", pa.uint16()),
    ("process_id", pa.uint32()),
    ("thread_id", pa.uint32()),
    ("activity_id", pa.string()),
    ("related_activity_id", pa.string()),
    ("keywords", pa.string()),
    ("payload_xml", pa.string()),
])
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
FILETIME_UNIX_EPOCH = 116_444_736_000_000_000
TRACE_HEADER_GUID = "9e814aad-3204-11d2-9a82-006008a86939"
BATCH_ROWS = 32_768


def tag(element):
    return element.tag.rsplit("}", 1)[-1]


def integer(value):
    if not value:
        return None
    return int(value, 16 if value.lower().startswith("0x") else 10)


def utc_nanoseconds(value, wall_offset_ns=None):
    # Windows XML retains 100 ns precision. datetime alone only preserves microseconds.
    if not value:
        return None
    match = re.fullmatch(r"(.+?)(?:[.](\d{1,9}))?(Z|[+-]\d\d:\d\d)", value)
    if not match:
        raise ValueError(f"Unexpected ETW timestamp: {value}")
    base, fraction, zone = match.groups()
    if wall_offset_ns is not None:
        zone = "Z"
    delta = datetime.fromisoformat(base + zone) - EPOCH
    ticks = (delta.days * 86400 + delta.seconds) * 1_000_000_000
    return ticks + int((fraction or "").ljust(9, "0")) + (wall_offset_ns or 0)


def records(source):
    """Parse and release one event at a time from tracerpt's XML."""
    parents = []
    for action, element in XML.iterparse(source, events=("start", "end")):
        if action == "start":
            parents.append(element)
            continue
        if tag(element) == "Event":
            yield element
            if len(parents) > 1:
                parents[-2].remove(element)
        parents.pop()


def parse_event(event, wall_offset_ns=None):
    top = {tag(element): element for element in event}
    system = {tag(element): element for element in top.get("System", ())}
    fields = {name: element.text for name, element in system.items()}
    attributes = {name: element.attrib for name, element in system.items()}
    provider = attributes.get("Provider", {})
    guid = provider.get("Guid", "").strip("{}").lower()
    name = PROVIDER_GUIDS.get(guid, provider.get("Name"))
    if name not in PROVIDERS:
        return None, None
    execution = attributes.get("Execution", {})
    correlation = attributes.get("Correlation", {})
    clock = attributes.get("TimeCreated", {}).get("SystemTime")
    payload = "".join(
        XML.tostring(element, encoding="unicode")
        for key, element in top.items() if key != "System"
    )
    return name, {
        "timestamp_utc": utc_nanoseconds(clock, wall_offset_ns),
        "decoder_timestamp": clock,
        "event_id": integer(fields.get("EventID")),
        "version": integer(fields.get("Version")),
        "task": integer(fields.get("Task")),
        "opcode": integer(fields.get("Opcode")),
        "level": integer(fields.get("Level")),
        "process_id": integer(execution.get("ProcessID")),
        "thread_id": integer(execution.get("ThreadID")),
        "activity_id": correlation.get("ActivityID"),
        "related_activity_id": correlation.get("RelatedActivityID"),
        "keywords": fields.get("Keywords"),
        "payload_xml": payload or None,
    }


def write_provider_files(xml, output):
    batches = {name: [] for name in PROVIDERS}
    counts = dict.fromkeys(PROVIDERS, 0)
    missing_timestamps = dict.fromkeys(PROVIDERS, 0)
    unmatched = 0
    header_loss = {}
    correction_ns = None
    wall_offset_ns = None
    with ExitStack() as stack:
        writers = {
            name: stack.enter_context(
                pq.ParquetWriter(output / f"{stem}.parquet", SCHEMA, compression="zstd")
            )
            for name, stem in PROVIDERS.items()
        }
        for event in records(xml):
            name, row = parse_event(event, wall_offset_ns)
            if row is None:
                unmatched += 1
                clock = event.find("./{*}System/{*}TimeCreated")
                provider = event.find("./{*}System/{*}Provider")
                if provider is None or provider.get("Guid", "").strip("{}").lower() != TRACE_HEADER_GUID:
                    continue
                for element in event.iter():
                    field = element.attrib.get("Name", tag(element))
                    if field in ("EventsLost", "BuffersLost", "LogBuffersLost"):
                        try:
                            header_loss[field] = integer(element.text)
                        except ValueError:
                            continue
                    if field == "StartTime" and clock is not None:
                        try:
                            start = integer(element.text)
                        except ValueError:
                            continue
                        if start:
                            header_time = clock.get("SystemTime")
                            canonical_ns = (start - FILETIME_UNIX_EPOCH) * 100
                            correction_ns = canonical_ns - utc_nanoseconds(header_time)
                            # tracerpt can emit both the correct offset and an offset
                            # rounded one minute away within the same trace.
                            wall_offset_ns = canonical_ns - utc_nanoseconds(header_time, 0)
                continue
            if row["timestamp_utc"] is None:
                missing_timestamps[name] += 1
            counts[name] += 1
            batch = batches[name]
            batch.append(row)
            if len(batch) == BATCH_ROWS:
                writers[name].write_table(pa.Table.from_pylist(batch, schema=SCHEMA))
                batch.clear()
        for name, batch in batches.items():
            if batch:
                writers[name].write_table(pa.Table.from_pylist(batch, schema=SCHEMA))
    return {
        "provider_rows": counts, "missing_timestamps": missing_timestamps,
        "other_records": unmatched, "header_loss_fields": header_loss,
        "header_timestamp_correction_ns": correction_ns,
        "anchored_wall_offset_ns": wall_offset_ns,
    }


def convert_step(source, target, runner=run_command):
    with TemporaryDirectory(dir=target.parent, prefix=".convert_") as workspace:
        workspace = Path(workspace)
        xml = workspace / "trace.xml"
        staging = workspace / "publish"
        staging.mkdir()
        summary = staging / "tracerpt_summary.txt"
        runner(commands.trace_xml(source, xml, summary), timeout=None)
        stats = write_provider_files(xml, staging)
        if not any(stats["provider_rows"].values()):
            raise ValueError("The ETL decoder produced no records from either configured graphics provider.")
        stats["input"] = str(source)
        stats["input_bytes"] = source.stat().st_size
        write_json(staging / "export.json", stats)
        staging.rename(target)
    return stats


def convert_run(run, output_root):
    run = run.resolve(strict=True)
    steps = sorted(
        (step for step in run.iterdir() if step.is_dir() and STEP.fullmatch(step.name)),
        key=lambda step: int(step.name.split("_", 1)[0]),
    )
    if not steps:
        raise ValueError(f"No indexed capture steps under {run}")
    output = (output_root / run.name).resolve()
    if output.is_relative_to(run) or run.is_relative_to(output):
        raise ValueError("The export destination must be separate from the raw run.")
    output.mkdir(parents=True, exist_ok=True)
    results = {}
    for step in steps:
        source = step / "graphics.etl"
        target = output / step.name
        if not source.is_file():
            results[step.name] = {"status": "missing_etl"}
            continue
        if target.exists():
            try:
                stats = json.loads((target / "export.json").read_text(encoding="utf-8"))
                if stats["input"] != str(source) or stats["input_bytes"] != source.stat().st_size:
                    raise ValueError("Existing export refers to a different input.")
                for stem in PROVIDERS.values():
                    pq.read_metadata(target / f"{stem}.parquet")
                results[step.name] = {"status": "already_exported", **stats}
            except (OSError, ValueError, KeyError) as error:
                results[step.name] = {"status": "failed", "error": str(error)}
            continue
        print(f"Converting {step.name}", flush=True)
        try:
            results[step.name] = {"status": "exported", **convert_step(source, target)}
        except (OSError, ValueError, RuntimeError, XML.ParseError) as error:
            results[step.name] = {"status": "failed", "error": str(error)}
            print(f"{step.name}: {error}", file=sys.stderr)
    write_json(output / "export_summary.json", {"source_run": str(run), "steps": results})
    print(output)
    return int(any(item["status"] in ("failed", "missing_etl") for item in results.values()))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_directory", type=Path)
    parser.add_argument("--output-root", type=Path, default=layout.SHARED_CAPTURE)
    args = parser.parse_args(argv)
    try:
        return convert_run(args.run_directory, args.output_root)
    except (OSError, ValueError, RuntimeError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
