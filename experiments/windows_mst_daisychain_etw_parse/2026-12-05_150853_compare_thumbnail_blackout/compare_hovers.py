"""Compare cue-aligned graphics events across thumbnail hovers."""

import csv
import json
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parent
RUN_ID = "2026-12-05_135649_682055_dpout_disconnected"
CAPTURE = ROOT.parent / "capture" / RUN_ID
RAW = ROOT.parent / "2026-12-05_081933_capture_display_actions" / "artifacts" / RUN_ID
ARTIFACTS = ROOT / "artifacts"
STEPS = {
    "002_thumbnail": "primary comparison",
    "003_thumbnail": "second comparison",
    "005_thumbnail": "reported blackout",
    "000_dp12_enable": "display-path transition reference",
}
PROVIDERS = ("dxgkrnl", "dwm_core")
DIAGNOSTIC_TASK = (
    r"(?i)hot.?plug|settimings|link.?train|retrain|topology|monitor.*(arrival|removal|power)|"
    r"tdr|timeout.?detected|restartfromtimeout|modecache|setdisplaymode|vidpnsourcevisibility|"
    r"displays?config|discardallocation"
)
DIAGNOSTIC_PAYLOAD = r"(?i)DdiSetTimingsFromVidPn|DmmMiniportInterfaceQueryVidPnInterface|DXGKDDI_.*RESETFROMTIMEOUT"
DISPLAY_ACTIVITY = r"(?i)vsync|present|flip|schedule_render|process_frame"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_csv(db, filename, sql, parameters=None):
    result = db.execute(sql, parameters or [])
    with (ARTIFACTS / filename).open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(column[0] for column in result.description)
        writer.writerows(result.fetchall())


def main():
    summary = {"run_id": RUN_ID, "duckdb_version": duckdb.__version__, "steps": {}}
    with duckdb.connect() as db:
        db.execute("CREATE TABLE inputs (step VARCHAR, marker_ns BIGINT, filename VARCHAR, provider VARCHAR)")
        for step, role in STEPS.items():
            marker_path = RAW / step / "action_marker.json"
            marker = read_json(marker_path)
            export = read_json(CAPTURE / step / "export.json")
            summary["steps"][step] = {
                "role": role,
                "marker": marker,
                "parquet_inputs": [f"../capture/{RUN_ID}/{step}/{p}.parquet" for p in PROVIDERS],
                "raw_marker": f"../{marker_path.relative_to(ROOT.parent).as_posix()}",
                "provider_rows": export["provider_rows"],
                "missing_timestamps": export["missing_timestamps"],
                "header_loss_fields": export["header_loss_fields"],
            }
            for provider in PROVIDERS:
                db.execute("INSERT INTO inputs VALUES (?, ?, ?, ?)", [
                    step, marker["marker"]["utc_unix_ns"],
                    str(CAPTURE / step / f"{provider}.parquet"), provider,
                ])

        files = [row[0] for row in db.execute("SELECT filename FROM inputs").fetchall()]
        db.read_parquet(files, filename=True).create_view("trace")
        db.execute("""
            CREATE TEMP TABLE events AS
            SELECT step, provider, event_id, version, task, opcode, level, keywords,
                   process_id, thread_id, activity_id, related_activity_id,
                   epoch_ns(timestamp_utc) - marker_ns AS relative_ns,
                   regexp_extract(payload_xml, '<ns0:Task>([^<]+)</ns0:Task>', 1) AS task_name,
                   payload_xml
            FROM trace JOIN inputs USING (filename)
            WHERE epoch_ns(timestamp_utc) - marker_ns >= -3000000000
              AND epoch_ns(timestamp_utc) - marker_ns < 8000000000
        """)
        write_csv(db, "descriptor_counts.csv", """
            SELECT step, provider, event_id, version, task, opcode, level, keywords, task_name,
                   count(*) FILTER (WHERE relative_ns < 0) AS baseline,
                   count(*) FILTER (WHERE relative_ns >= 0) AS post_marker
            FROM events GROUP BY ALL ORDER BY step, provider, post_marker DESC, event_id
        """)
        write_csv(db, "activity_100ms.csv", """
            WITH activity AS (
                SELECT step, provider, CAST(floor(relative_ns / 100000000) AS INTEGER) AS bin,
                       count(*) AS records
                FROM events GROUP BY ALL
            )
            SELECT inputs.step, inputs.provider, bins.bin / 10.0 AS start_seconds,
                   coalesce(activity.records, 0) AS records
            FROM inputs CROSS JOIN range(-30, 80) AS bins(bin)
            LEFT JOIN activity USING (step, provider, bin)
            ORDER BY step, provider, bin
        """)
        write_csv(db, "diagnostic_events.csv", """
            SELECT step, provider, relative_ns / 1e9 AS seconds, event_id, version, task,
                   opcode, task_name, process_id, thread_id, activity_id, related_activity_id,
                   payload_xml
            FROM events
            WHERE regexp_matches(task_name, ?) OR regexp_matches(payload_xml, ?)
            ORDER BY step, relative_ns, provider, event_id
        """, [DIAGNOSTIC_TASK, DIAGNOSTIC_PAYLOAD])
        write_csv(db, "display_activity_100ms.csv", """
            SELECT step, provider, floor(relative_ns / 100000000) / 10 AS start_seconds,
                   event_id, version, task, opcode, task_name, count(*) AS records
            FROM events WHERE regexp_matches(task_name, ?)
            GROUP BY ALL ORDER BY step, provider, start_seconds, event_id
        """, [DISPLAY_ACTIVITY])
        write_csv(db, "vsync_cadence.csv", """
            WITH cadence AS (
                SELECT step, task_name, event_id, version, task, opcode, relative_ns,
                       (relative_ns - lag(relative_ns) OVER (
                           PARTITION BY step, task_name, event_id, version, task, opcode
                           ORDER BY relative_ns
                       )) / 1e6 AS gap_ms
                FROM events
                WHERE provider = 'dxgkrnl' AND relative_ns >= 0
                  AND task_name IN ('VSyncInterrupt', 'VSyncDPCMultiPlane')
            )
            SELECT step, task_name, event_id, version, task, opcode, count(*) AS records,
                   median(gap_ms) AS median_gap_ms, max(gap_ms) AS max_gap_ms,
                   arg_max(relative_ns / 1e9 - gap_ms / 1e3, gap_ms) AS largest_gap_start_s
            FROM cadence GROUP BY ALL ORDER BY step, event_id
        """)

    (ARTIFACTS / "comparison_inputs.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
