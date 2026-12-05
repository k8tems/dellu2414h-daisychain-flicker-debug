# Collector verification

The live Windows display-state and NVIDIA snapshot checks returned usable
records. On the checkout's current desktop, Windows reported two U2414H
targets at 1920×1080 and 60 Hz. The NVIDIA sample returned P-state, clocks,
connected display IDs, and a decoder utilization sampling period of 100 ms.
These checks did not exercise an MST transition.

## Polling without ETW

The [benchmark](../test/artifacts/2026-12-05_085327_286622_polling_benchmark/benchmark.json)
ran two-second cases for each source alone and together at both intervals.
There were no missed deadlines or failed polls in these cases.

| Both collectors running | Display-state median call | NVIDIA median call | Slowest NVIDIA call |
| --- | ---: | ---: | ---: |
| 50 ms interval | 0.27 ms | 17.51 ms | 37.95 ms |
| 100 ms interval | 0.29 ms | 17.67 ms | 32.34 ms |

At the 50 ms setting, the maximum gap between NVIDIA poll starts was
63.08 ms. The measurement describes the idle desktop with ETW off and
does not establish the cadence during modesetting or link recovery.

## Offline reference export

Windows `tracerpt` decoded the 251 MB November 28 reference ETL. It produced
about 2.73 GB of temporary XML. The provider row counts matched the earlier
Parquet profile.

| Provider | Rows |
| --- | ---: |
| Microsoft-Windows-DxgKrnl | 2,102,163 |
| Microsoft-Windows-Dwm-Core | 363,677 |

The decoder emitted both `+08:59` and `+09:00` offsets for the same
JST recording. The exporter now uses the ETW header's FILETIME as the
clock anchor and retains each original decoder timestamp for inspection.
Applying the corrected conversion to all decoded records yielded zero
timestamp mismatches against the earlier FILETIME export. The header also
reported 129,304 lost events.
[Clock verification](../test/artifacts/2026-12-05_085948_223441_reference_clock_validation/clock_verification.json)

## Remaining live checks

The ETW smoke command reached the administrator preflight and exited because
the available Windows process was not elevated. Starting and finalizing
live ETW sessions, exporting Windows Event Logs, and exercising the physical
DP 1.2 and Netflix steps still need an elevated interactive trial.
