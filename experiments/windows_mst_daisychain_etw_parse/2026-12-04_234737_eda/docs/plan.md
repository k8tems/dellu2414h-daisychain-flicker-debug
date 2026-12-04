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

Use `../capture/2026_12_04_000000_old/graphics.parquet` as the primary input,
relative to the experiment root. Query it in place and select the columns and
time window needed for each analysis. The same directory holds the original
`graphics.etl`, the `graphics.csv` export, `providers.txt`, and
`descriptions_14_16_secs.csv` for cross-checking. The directory timestamp is
a migration label. The ETW header dates the capture to November 28, 2026 JST.
Capture settings and the blackout timestamp within the trace still need
confirmation.

## Source experiment

None.

## Copied helpers

No helper packages were copied.

## Scripts and execution order

Run `profile_trace.py` with the project Python environment to inspect the
Parquet schema, row count, timestamp range, ETW session duration, and event
counts. The script writes `artifacts/trace_profile.json`. Then align the
blackout with the trace timeline and compare nearby graphics events with
baseline activity. Consult the original ETL if relevant fields are missing
from the export.

## Environment requirements

- Python 3.12 is available in the project virtual environment.
- `duckdb` queries Parquet directly. The profiling run used DuckDB 2.0.1.
- An ETW reader is needed if the original ETL requires further decoding.

## Expected outputs

Write any provider inventory, filtered event timeline, and intermediate
exports under `artifacts/`.

