# Preliminary ETW trace profile

`profile_trace.py` ran with Python 3.12 and DuckDB 2.0.1 against the shared
`graphics.parquet`. The [profile](../artifacts/trace_profile.json) records the
complete schema and trace statistics.

The export contains 2,465,842 rows across 20 columns. Every `Clock-Time`
value parsed as an integer. The exported timestamps span 60.0167234 seconds.
The session header indicates a duration of 60.020447 seconds and reports
129,304 lost events. The header gives no timing breakdown of those losses.

The graphics rows come from `Microsoft-Windows-DxgKrnl` and
`Microsoft-Windows-Dwm-Core`. The blackout has yet to be aligned with the
trace, so the profile does not establish what happened during it.
