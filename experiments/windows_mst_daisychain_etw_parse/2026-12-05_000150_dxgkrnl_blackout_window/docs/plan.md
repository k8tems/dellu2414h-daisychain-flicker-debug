# DxgKrnl activity around the candidate blackout

## Experiment identity

- Group: `windows_mst_daisychain_etw_parse`
- Name: `dxgkrnl_blackout_window`

## Objective

Compare Windows graphics activity around the reported whole-screen blackout
after a Netflix thumbnail expanded.

## Hypotheses and acceptance criteria

Look for an interruption in compositor activity or a burst of display-path
operations. Compare event signatures across equal-length windows and retain
timestamped payload matches so findings can be checked against the trace.

## Canonical inputs

Query `../capture/2026_12_04_000000_old/graphics.parquet` in place. Use the
exported `EventTrace/Header` clock as the trace origin. The filename
`descriptions_14_16_secs.csv` suggests 14–16 seconds as a starting search
window. Its alignment with the visible blackout remains unverified.

## Source experiment

[Preliminary trace profile](../../2026-12-04_234737_eda/docs/result_interpretation.md).

## Copied helpers

No helper packages were copied.

## Scripts and execution order

Run `compare_windows.py` with the project Python environment. Compare
half-open intervals at 12–14, 14–16, and 16–18 seconds. Use the first window as
the baseline and the last to inspect what follows the candidate window.
Group records by provider and event signature, count both providers in 100 ms
bins, and inspect timestamped payload text matches.

## Environment requirements

Python 3.12 and DuckDB 2.0.1.

## Expected outputs

Save window totals, grouped event counts, 100 ms activity counts, and
timestamped text matches under `artifacts/`.

