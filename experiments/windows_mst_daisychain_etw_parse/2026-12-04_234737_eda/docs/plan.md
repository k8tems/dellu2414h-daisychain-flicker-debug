# Windows MST ETW exploratory analysis

## Experiment identity

- Group: `windows_mst_daisychain_etw_parse`
- Name: `eda`

## Objective

Assess whether the saved Windows ETW trace shows a graphics or display-path
event around the reported two-second U2414H blackout after a Netflix thumbnail
expanded.

## Hypotheses and acceptance criteria

Check whether the trace covers the blackout and includes usable graphics
events. Look for a display-driver reset, a display-path change, or a gap in
desktop flips. Record timing uncertainty and gaps in provider coverage.

## Canonical inputs

Use `../etw/` from the experiment root, the shared input directory for this
experiment group. It contains `graphics.etl`, `graphics.csv`,
`graphics.parquet`, `providers.txt`, and `descriptions_14_16_secs.csv`.
Reference these files in place. Capture settings and the blackout timestamp
within the trace still need confirmation.

## Source experiment

None.

## Copied helpers

No helper packages were copied.

## Scripts and execution order

Confirm the input trace and align the blackout with its timeline. Inspect
graphics events around that interval and compare them with nearby baseline
activity. Script selection is pending trace inspection.

## Environment requirements

An ETW reader that can decode the graphics providers present in the capture.

## Expected outputs

Write any provider inventory, filtered event timeline, and intermediate
exports under `artifacts/`.

