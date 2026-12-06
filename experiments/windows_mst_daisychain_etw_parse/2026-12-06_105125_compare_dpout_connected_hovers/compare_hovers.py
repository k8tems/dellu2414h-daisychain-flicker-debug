"""Compare cue-aligned graphics events across thumbnail hovers."""

import csv
import json
from concurrent.futures import ProcessPoolExecutor
from itertools import groupby, pairwise
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import pyarrow
import yaml

from decode_etl import decode


ROOT = Path(__file__).resolve().parent
RUN_ID = "2026-12-05_134808_977399_dpout_connected"
RAW = ROOT.parent / "2026-12-05_081933_capture_display_actions" / "artifacts" / RUN_ID
ARTIFACTS = ROOT / "artifacts"
CONTROL = "001_thumbnail"
STEPS = (CONTROL, "007_thumbnail", "008_thumbnail", "011_thumbnail")
PROVIDERS = ("dxgkrnl", "dwm_core")
DIAGNOSTIC_TASK = (
    r"(?i)hot.?plug|settimings|link.?train|retrain|topology|monitor.*(arrival|removal|power)|"
    r"tdr|timeout.?detected|restartfromtimeout|modecache|setdisplaymode|vidpnsourcevisibility|"
    r"displays?config|discardallocation"
)
DIAGNOSTIC_PAYLOAD = r"(?i)DdiSetTimingsFromVidPn|DmmMiniportInterfaceQueryVidPnInterface|DXGKDDI_.*RESETFROMTIMEOUT"
DISPLAY_ACTIVITY = r"(?i)vsync|present|flip|schedule_render|process_frame"
OUTPUT_CONTROL = r"(?i)^opm|^DpiDispatchPnp$|^DpiDispatchInternalIoctl$"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_csv(db, filename, sql, parameters=None):
    result = db.execute(sql, parameters or [])
    with (ARTIFACTS / filename).open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(column[0] for column in result.description)
        writer.writerows(result.fetchall())


def polling(step_path, marker):
    reference = marker["marker"]["monotonic_ns"]
    summary = {}
    for source in ("display_state", "nvidia"):
        with (step_path / f"{source}.jsonl").open(encoding="utf-8") as stream:
            rows = [json.loads(line) for line in stream]
        times = [(row["start"]["monotonic_ns"] - reference) / 1e9 for row in rows]
        valid = [(time, row["sample"]) for time, row in zip(times, rows) if "sample" in row]
        result = {
            "samples": len(rows),
            "errors": [(time, row["error"]) for time, row in zip(times, rows) if "error" in row],
            "missed_deadlines": sum(row["missed_deadlines"] for row in rows),
            "max_start_gap_ms": max((end - start) * 1000 for start, end in pairwise(times)),
        }
        if source == "display_state":
            result["states"] = [
                {"seconds": next(group)[0], "state": state}
                for state, group in groupby(valid, key=lambda pair: pair[1])
            ]
        else:
            gpus = [(time, sample["gpus"][0]) for time, sample in valid]
            result["states"] = [
                {"seconds": next(group)[0], "state": state}
                for state, group in groupby(gpus, key=lambda pair: pair[1]["connected_displays"])
            ]
            result["decoder_activity"] = [
                {"seconds": time, **gpu["decoder"]}
                for time, gpu in gpus if gpu["decoder"]["status"] or gpu["decoder"]["percent"]
            ]
        summary[source] = result
    return summary


def compare(capture, exports):
    annotations = yaml.safe_load((RAW / "annotations.yaml").read_text(encoding="utf-8"))["steps"]
    summary = {
        "run_id": RUN_ID, "control": CONTROL, "duckdb_version": duckdb.__version__,
        "pyarrow_version": pyarrow.__version__, "pyyaml_version": yaml.__version__,
        "event_log_export_status": read_json(RAW / "event_logs/status.json"),
        "steps": {},
    }
    with duckdb.connect() as db:
        db.execute("CREATE TABLE inputs (step VARCHAR, marker_ns BIGINT, filename VARCHAR, provider VARCHAR)")
        for step in STEPS:
            marker_path = RAW / step / "action_marker.json"
            marker = read_json(marker_path)
            summary["steps"][step] = {
                "outcome": annotations[step]["outcome"],
                "marker": marker,
                "raw_marker": f"../{marker_path.relative_to(ROOT.parent).as_posix()}",
                "raw_etl": f"../{marker_path.with_name('graphics.etl').relative_to(ROOT.parent).as_posix()}",
                "etl_bytes": marker_path.with_name("graphics.etl").stat().st_size,
                "decode": exports[step],
                "polling": polling(marker_path.parent, marker),
            }
            for provider in PROVIDERS:
                db.execute("INSERT INTO inputs VALUES (?, ?, ?, ?)", [
                    step, marker["marker"]["utc_unix_ns"],
                    str(capture / step / f"{provider}.parquet"), provider,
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
        write_csv(db, "output_control_events.csv", """
            SELECT step, relative_ns / 1e9 AS seconds, event_id, version, task, opcode,
                   task_name, process_id, thread_id, activity_id, related_activity_id, payload_xml
            FROM events
            WHERE provider = 'dxgkrnl' AND regexp_matches(task_name, ?)
            ORDER BY step, relative_ns, event_id
        """, [OUTPUT_CONTROL])
        write_csv(db, "display_activity_100ms.csv", """
            SELECT step, provider, floor(relative_ns / 100000000) / 10 AS start_seconds,
                   event_id, version, task, opcode, task_name, count(*) AS records
            FROM events WHERE regexp_matches(task_name, ?)
            GROUP BY ALL ORDER BY step, provider, start_seconds, event_id
        """, [DISPLAY_ACTIVITY])
        write_csv(db, "vsync_cadence.csv", r"""
            WITH vsync AS (
                SELECT step, task_name, event_id, version, task, opcode, relative_ns,
                       regexp_extract(payload_xml, 'Name="(?:VidPnTargetId|TargetId)">\s*([^<]+)', 1)
                           AS payload_target,
                       regexp_extract(payload_xml, 'Name="(?:VidPnSourceId|SourceId)">\s*([^<]+)', 1)
                           AS payload_source,
                       regexp_extract(payload_xml, 'Name="(?:hAdapter|pDxgAdapter)">\s*([^<]+)', 1)
                           AS payload_adapter
                FROM events
                WHERE provider = 'dxgkrnl' AND relative_ns >= 0
                  AND task_name IN ('VSyncInterrupt', 'VSyncDPCMultiPlane', 'VSyncDPC')
            ), cadence AS (
                SELECT *,
                       (relative_ns - lag(relative_ns) OVER (
                           PARTITION BY step, task_name, event_id, version, task, opcode,
                                        payload_adapter, payload_target, payload_source
                           ORDER BY relative_ns
                       )) / 1e6 AS gap_ms
                FROM vsync
            )
            SELECT step, task_name, event_id, version, task, opcode,
                   payload_adapter, payload_target, payload_source, count(*) AS records,
                   median(gap_ms) AS median_gap_ms, max(gap_ms) AS max_gap_ms,
                   arg_max(relative_ns / 1e9 - gap_ms / 1e3, gap_ms) AS largest_gap_start_s
            FROM cadence GROUP BY ALL ORDER BY step, event_id, payload_adapter, payload_target, payload_source
        """)
        write_csv(db, "vsync_gaps.csv", r"""
            WITH vsync AS (
                SELECT step, relative_ns,
                       regexp_extract(payload_xml, 'Name="VidPnTargetId">\s*([^<]+)', 1) AS target,
                       regexp_extract(payload_xml, 'Name="(?:hAdapter|pDxgAdapter)">\s*([^<]+)', 1) AS adapter
                FROM events WHERE provider = 'dxgkrnl' AND task_name = 'VSyncInterrupt'
            ), intervals AS (
                SELECT *, lag(relative_ns) OVER (
                    PARTITION BY step, adapter, target ORDER BY relative_ns
                ) AS previous_ns
                FROM vsync
            )
            SELECT step, adapter, target, previous_ns / 1e9 AS start_seconds,
                   relative_ns / 1e9 AS end_seconds, (relative_ns - previous_ns) / 1e6 AS gap_ms
            FROM intervals WHERE relative_ns - previous_ns >= 25000000
            ORDER BY step, target, start_seconds
        """)

    (ARTIFACTS / "comparison_inputs.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )


def main():
    with TemporaryDirectory(dir=ARTIFACTS, prefix=".decode_") as temporary:
        capture = Path(temporary)
        print(f"Decoding {', '.join(STEPS)}", flush=True)
        with ProcessPoolExecutor(max_workers=len(STEPS)) as pool:
            tasks = {
                step: pool.submit(decode, RAW / step / "graphics.etl", capture / step)
                for step in STEPS
            }
            exports = {step: task.result() for step, task in tasks.items()}
        print("Comparing decoded events and polling logs", flush=True)
        compare(capture, exports)


if __name__ == "__main__":
    main()
