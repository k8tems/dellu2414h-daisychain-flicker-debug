# Plan: Compare Dpout Connected Hovers

## Experiment identity

- Group: `windows_mst_daisychain_etw_parse`
- Name: `compare_dpout_connected_hovers`

## Objective

Compare normal hover `001` with delayed flicker `007`, immediate flicker
`008`, and screen 1 blackout with screen 2 flicker `011`, all from the
same DP Out connected run.

## Hypotheses and acceptance criteria

Look for topology or link changes, interruptions in the graphics event
cadence for either output, and differences in presentation and compositor
activity. Compare equivalent time windows relative to the hover cue and
record ETW loss and polling gaps. Treat the video annotations as symptom
labels. Their frame timing and mapping to Windows targets are unverified.

## Canonical inputs

Read ETLs, timestamps, JSONL polling logs and annotations in
`../2026-12-05_081933_capture_display_actions/artifacts/2026-12-05_134808_977399_dpout_connected/`.

## Source experiment

Reuse the capture experiment's [ETL decoder](../../2026-12-05_081933_capture_display_actions/src/parquet_export.py)
and adapt the preceding [DP Out disconnected comparison](../../2026-12-05_150853_compare_thumbnail_blackout/compare_hovers.py).
The relevant code is copied into this experiment so it can run independently.

## Copied helpers

No helper packages were copied.

## Scripts and execution order

1. Run `python compare_hovers.py` from this experiment. It uses
   `decode_etl.py` to decode the four requested ETLs into temporary provider
   Parquet files under this experiment's `artifacts/` directory.
2. Analyze the common interval from three seconds before the cue to eight
   seconds afterward. Count descriptors and time-bin provider activity.
   Split VSync cadence by the output identifier in the event payload when
   available. Use monotonic timestamps to summarize polling sample changes.
   Where event counts identify a candidate sequence, compare the timestamps
   and decoded payloads with per-target VSync gaps.
3. Review the output tables and write `docs/result_interpretation.md`.

## Environment requirements

Windows with `tracerpt`, Python 3.12, PyArrow 26.0.1, DuckDB 2.0.1,
and PyYAML 6.0.3. The experiment uses existing capture files.

## Expected outputs

CSV tables under `artifacts/` record event counts, timing, diagnostics,
and presentation activity. JSON records input provenance, loss data, and
polling differences. Temporary decoded files are removed after the run.

