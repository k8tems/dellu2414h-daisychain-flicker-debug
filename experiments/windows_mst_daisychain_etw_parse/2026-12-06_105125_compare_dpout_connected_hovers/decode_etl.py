"""Decode capture ETL records into provider Parquet files."""

import json
import re
import subprocess
from contextlib import ExitStack
from datetime import UTC, datetime
from pathlib import Path
from xml.etree import ElementTree as XML

import pyarrow as pa
import pyarrow.parquet as pq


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


def decode(source, target):
    target.mkdir()
    xml = target / "trace.xml"
    command = ["tracerpt", str(source), "-o", str(xml), "-of", "XML",
               "-summary", str(target / "tracerpt_summary.txt"), "-y"]
    result = subprocess.run(command, capture_output=True, text=True, errors="replace", check=False)
    if result.returncode:
        raise RuntimeError(f"tracerpt failed for {source}: {result.stderr or result.stdout}")
    stats = write_provider_files(xml, target)
    xml.unlink()
    if not any(stats["provider_rows"].values()):
        raise ValueError(f"No graphics provider records decoded from {source}")
    return stats
