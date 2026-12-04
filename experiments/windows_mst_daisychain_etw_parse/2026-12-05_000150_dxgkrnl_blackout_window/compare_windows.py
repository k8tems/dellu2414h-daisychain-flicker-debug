"""Compare a candidate blackout window with adjacent windows in the ETW export."""

import csv
import json
from itertools import groupby
from pathlib import Path

import duckdb


EXPERIMENT = Path(__file__).resolve().parent
TRACE_RELATIVE_PATH = "../capture/2026_12_04_000000_old/graphics.parquet"
TRACE = (EXPERIMENT / TRACE_RELATIVE_PATH).resolve()
ARTIFACTS = EXPERIMENT / "artifacts"
TICKS_PER_SECOND = 10_000_000
WINDOW_STARTS = (12, 14, 16)
WINDOW_SECONDS = 2


def write_csv(db: duckdb.DuckDBPyConnection, name: str, query: str) -> None:
    result = db.execute(query)
    with (ARTIFACTS / name).open("w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(column[0] for column in result.description)
        writer.writerows(result.fetchall())


def main() -> None:
    with duckdb.connect() as db:
        db.read_parquet(str(TRACE)).create_view("trace")
        origin, = db.execute("""
            SELECT CAST("Clock-Time" AS BIGINT) FROM trace
            WHERE "Event Name" = 'EventTrace' AND "Type" = 'Header'
        """).fetchone()
        windows = [
            (start, origin + start * TICKS_PER_SECOND,
             origin + (start + WINDOW_SECONDS) * TICKS_PER_SECOND)
            for start in WINDOW_STARTS
        ]
        db.execute("CREATE TABLE windows (start_s INTEGER, lo BIGINT, hi BIGINT)")
        db.executemany("INSERT INTO windows VALUES (?, ?, ?)", windows)
        db.execute("""
            CREATE TEMP TABLE selected AS
            SELECT start_s, (clock - ?) AS elapsed_ticks, "Event Name" AS provider,
                   "Event ID" AS event_id, "Version" AS version, "Task" AS task,
                   "Type" AS event_type, "Opcode" AS opcode, "User Data" AS payload
            FROM (
                SELECT *, try_cast("Clock-Time" AS BIGINT) AS clock FROM trace
            ) AS events
            JOIN windows ON clock >= lo AND clock < hi
            WHERE "Event Name" IN ('Microsoft-Windows-DxgKrnl', 'Microsoft-Windows-Dwm-Core')
        """, [origin])

        write_csv(db, "event_counts.csv", """
            SELECT provider, event_id, version, task, event_type, opcode,
                   count(*) FILTER (WHERE start_s = 12) AS before_count,
                   count(*) FILTER (WHERE start_s = 14) AS candidate_count,
                   count(*) FILTER (WHERE start_s = 16) AS after_count
            FROM selected GROUP BY ALL
            ORDER BY provider, candidate_count DESC, before_count DESC, after_count DESC, event_id
        """)
        write_csv(db, "activity_100ms.csv", """
            WITH counts AS (
                SELECT elapsed_ticks // 1000000 AS bin, provider, count(*) AS events
                FROM selected GROUP BY ALL
            )
            SELECT bins.bin / 10.0 AS start_seconds, providers.provider,
                   coalesce(counts.events, 0) AS events
            FROM range(120, 180) AS bins(bin)
            CROSS JOIN (VALUES ('Microsoft-Windows-DxgKrnl'), ('Microsoft-Windows-Dwm-Core'))
                AS providers(provider)
            LEFT JOIN counts ON counts.bin = bins.bin AND counts.provider = providers.provider
            ORDER BY start_seconds, provider
        """)
        write_csv(db, "diagnostic_text_matches.csv", r"""
            SELECT elapsed_ticks / 10000000.0 AS elapsed_seconds, provider,
                   event_id, version, task, event_type, opcode, payload
            FROM selected
            WHERE regexp_matches(payload,
                '(?i)hot.?plug|vidpn|retrain|link.?training|topology|\\btdr\\b|timeout|reset')
            ORDER BY elapsed_ticks, provider, event_id, payload
        """)
        totals = db.execute("""
            SELECT start_s, provider, count(*) FROM selected
            GROUP BY ALL ORDER BY start_s, provider
        """).fetchall()

    summary = {
        "input": TRACE_RELATIVE_PATH,
        "duckdb_version": duckdb.__version__,
        "origin_filetime_ticks": str(origin),
        "window_seconds": WINDOW_SECONDS,
        "candidate_start_seconds": 14,
        "candidate_alignment": "Inferred from descriptions_14_16_secs.csv filename; unverified",
        "windows": [
            {"start_seconds": start, "counts": {row[1]: row[2] for row in group}}
            for start, group in groupby(totals, key=lambda row: row[0])
        ],
    }
    (ARTIFACTS / "window_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
