"""Profile the shared ETW Parquet export without changing it."""

import json
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import duckdb


EXPERIMENT_DIR = Path(__file__).resolve().parent
TRACE_RELATIVE_PATH = "../capture/2026_12_04_000000_old/graphics.parquet"
TRACE_PATH = (EXPERIMENT_DIR / TRACE_RELATIVE_PATH).resolve()
REPORT_PATH = EXPERIMENT_DIR / "artifacts" / "trace_profile.json"
FILETIME_EPOCH = datetime(1601, 1, 1, tzinfo=UTC)
TICKS_PER_SECOND = 10_000_000
JST = timezone(timedelta(hours=9))


def timestamp(ticks: int) -> dict:
    seconds, fraction = divmod(ticks, TICKS_PER_SECOND)
    instant = FILETIME_EPOCH + timedelta(seconds=seconds)
    return {
        "filetime_ticks": str(ticks),
        "utc": f"{instant:%Y-%m-%dT%H:%M:%S}.{fraction:07d}Z",
        "jst": f"{instant.astimezone(JST):%Y-%m-%dT%H:%M:%S}.{fraction:07d}+09:00",
    }


def time_range(first: int, last: int) -> dict:
    return {
        "first": timestamp(first),
        "last": timestamp(last),
        "duration_seconds": (last - first) / TICKS_PER_SECOND,
    }


def main() -> None:
    with duckdb.connect() as db:
        db.read_parquet(str(TRACE_PATH)).create_view("trace")
        columns = db.execute("DESCRIBE trace").fetchall()
        metadata_rows, row_groups, writer = db.execute(
            "SELECT num_rows, num_row_groups, created_by FROM parquet_file_metadata(?)",
            [str(TRACE_PATH)],
        ).fetchone()
        rows, missing, invalid, first, last, first_event, last_event = db.execute(
            '''
            WITH clocks AS (
                SELECT "Event Name" AS event_name,
                       nullif(trim("Clock-Time"), '') AS raw_clock,
                       try_cast(nullif(trim("Clock-Time"), '') AS BIGINT) AS ticks
                FROM trace
            )
            SELECT count(*),
                   count(*) FILTER (WHERE raw_clock IS NULL),
                   count(*) FILTER (WHERE raw_clock IS NOT NULL AND ticks IS NULL),
                   min(ticks), max(ticks),
                   min(ticks) FILTER (WHERE event_name <> 'EventTrace'),
                   max(ticks) FILTER (WHERE event_name <> 'EventTrace')
            FROM clocks
            '''
        ).fetchone()
        event_groups = db.execute(
            '''
            SELECT "Event Name", count(*), count(DISTINCT "Type")
            FROM trace
            GROUP BY "Event Name"
            ORDER BY count(*) DESC, "Event Name"
            '''
        ).fetchall()
        (header_clock, header_payload), = db.execute(
            '''
            SELECT CAST("Clock-Time" AS BIGINT), "User Data"
            FROM trace
            WHERE "Event Name" = 'EventTrace' AND "Type" = 'Header'
            '''
        ).fetchall()

    if rows != metadata_rows or first is None or first_event is None:
        raise ValueError("The trace has inconsistent row counts or no usable event clocks.")

    # These positions are specific to the flattened User Data array in this export.
    # https://learn.microsoft.com/windows/win32/etw/eventtrace-header
    header = json.loads(header_payload)
    session_start = int(header[17])
    session_end = int(header[4])
    if session_start != header_clock or session_end < session_start:
        raise ValueError("The exported ETW header does not match the expected layout.")

    report = {
        "input": TRACE_RELATIVE_PATH,
        "duckdb_version": duckdb.__version__,
        "file_bytes": TRACE_PATH.stat().st_size,
        "parquet_writer": writer,
        "row_groups": row_groups,
        "row_count": rows,
        "column_count": len(columns),
        "etw_header_events_lost": int(header[11]),
        "columns": [
            {"name": name, "type": data_type, "nullable": nullable == "YES"}
            for name, data_type, nullable, *_ in columns
        ],
        "clock_time": {
            "column": "Clock-Time",
            "encoding": "Windows FILETIME, 100-nanosecond ticks since 1601-01-01 UTC",
            "missing_rows": missing,
            "invalid_rows": invalid,
            "all_rows": time_range(first, last),
            "excluding_eventtrace_metadata": time_range(first_event, last_event),
            "etw_session_header": time_range(session_start, session_end),
        },
        "event_name_counts": [
            {"name": name, "rows": count, "distinct_types": types}
            for name, count, types in event_groups
        ],
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(REPORT_PATH)


if __name__ == "__main__":
    main()
