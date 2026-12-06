# Standalone OPM monitor query

## Experiment identity

- Group `windows_widevine_flicker`
- Name `standalone_opm_monitor_query`

## Objective and hypothesis

Call `OPMGetVideoOutputsFromHMONITOR` directly to test whether the call
can reproduce the display symptom independently of Widevine. The
[preceding debugger experiment](../../2026-12-06_205102_dbg_dxva2_calls/docs/result_interpretation.md)
observed this export during `CDM.Initialize()`.

## Inputs and environment

Use Windows, Python with its standard-library `ctypes` module, the
Windows system copy of `dxva2.dll`, and the monitor handles exposed to
the probe's desktop by `EnumDisplayMonitors`. The local execution uses
x64 Python. There are no repository binary inputs or copied helpers.

## Execution and evidence

Run [query_opm_outputs.py](../query_opm_outputs.py) from the experiment
directory and save its standard output to a new CSV in `artifacts/`.
For example, in PowerShell:

```powershell
$runStamp = Get-Date -Format 'yyyy-MM-dd_HHmmss'
python -B .\query_opm_outputs.py | Tee-Object -FilePath "artifacts/${runStamp}_opm_outputs.csv"
```

The original baseline made one call per enumerated handle with
`OPM_VOS_OPM_SEMANTICS`. The probe releases each returned
`IOPMVideoOutput` before freeing the array. Each row records the monitor
handle, desktop rectangle, HRESULT, returned output count on success,
and time inside the call. Any observation of a physical blackout must be recorded
separately from the API results.

[Microsoft API contract](https://learn.microsoft.com/en-us/windows/win32/api/opmapi/nf-opmapi-opmgetvideooutputsfromhmonitor)

## Follow-up replay

Repeated standalone runs produced no visible flicker or blackout, while
alternating runs of the [Widevine initialization probe](../../2026-12-06_205102_dbg_dxva2_calls/initialize.py)
still reproduced the flicker. To compare the calls directly, we logged the
`HMONITOR` and semantics value at each hit of
`OPMGetVideoOutputsFromHMONITOR` during `CDM.Initialize()`. The experimenter
reported these hits in order.

| Hit | HMONITOR | Display | Semantics |
| --- | --- | --- | --- |
| 1 | `0x0000000007B20981` | `DISPLAY1`, right-hand display | `1` |
| 2 | `0x0000000011610677` | `DISPLAY2`, primary left-hand display | `1` |

The script now uses `GetMonitorInfoW` to resolve both display names to
current handles before issuing any OPM calls. It calls
`OPMGetVideoOutputsFromHMONITOR` once for `DISPLAY1`, then once for
`DISPLAY2`, passing `OPM_VOS_OPM_SEMANTICS` (`1`) both times. The replay
CSV also records the display name and semantics for each call. Record
any visible flicker or blackout separately.
