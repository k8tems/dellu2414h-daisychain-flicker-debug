# Compare a normal thumbnail hover with a reported blackout

## Experiment identity

- Group: `windows_mst_daisychain_etw_parse`
- Name: `compare_thumbnail_blackout`

## Objective

Compare `002_thumbnail` with `005_thumbnail` from the newest DP Out
disconnected run. Look for Windows graphics events that distinguish the
reported blackout from an ordinary hover with sampled decoder activity.

## Hypotheses and acceptance criteria

Align by the recorded hover cue and compare provider activity and event
descriptors over a common interval. Check whether candidate differences
also occur on `003_thumbnail`, another hover with decoder activity and
no reported symptom. Use `000_dp12_enable` as a positive reference for
display-path transitions. Report capture loss fields and keep any timing
relative to the cue separate from visible symptom timing.

## Canonical inputs

- Provider Parquet files and per-step `export.json` in
  `../capture/2026-12-05_135649_682055_dpout_disconnected/`.
- Action markers and human video-review annotations in the corresponding
  raw run under `../2026-12-05_081933_capture_display_actions/artifacts/`.

## Source experiment

The [display-action capture](../../2026-12-05_081933_capture_display_actions/docs/plan.md)
produced the traces and cue markers. The
[earlier blackout analysis](../../2026-12-05_000150_dxgkrnl_blackout_window/docs/result_interpretation.md)
identified VidPn and timing operations worth checking.

## Copied helpers

No helper packages were copied.

## Scripts and execution order

Run `python compare_hovers.py` in this experiment. Group records by provider,
event ID, version, task and opcode. Use task names and payload fields
preserved by the decoder. Keep the raw numeric descriptors for follow-up
against provider-specific schema information. Compare periodic display
events and report display-path and recovery-related payload matches.

## Environment requirements

Python 3.12 and DuckDB 2.0.1. The comparison reads the existing Parquet files
and markers without collecting new data.

## Expected outputs

`artifacts/` holds per-descriptor counts, provider activity in 100 ms bins,
diagnostic matches and input/trace metadata. Interpret the results in
`docs/result_interpretation.md`.

