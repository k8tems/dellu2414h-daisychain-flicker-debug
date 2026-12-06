# Procmon captures for individual Widevine startup calls

## Experiment identity

- Group `windows_widevine_flicker`
- Name `procmon_stages`

## Objective

Collect a separate PID-filtered Procmon trace for each Widevine startup
call. Use the traces to see which calls coincide with graphics-related
activity in the Dell U2414H blackout investigation.

## Hypotheses and acceptance criteria

Check for graphics-related operations in each trace, especially display
enumeration, output-protection activity, and device I/O. A complete run
has four native PMLs, four matching CSVs, and a JSONL stage log. Each stage
can include capture synchronization and stage logging near the call.
Record any observed blackout separately from the trace interpretation.

## Canonical inputs

- `bin/widevine/widevinecdm.dll`, Windows x64 version `4.10.3112.0`,
  size `22,970,008` bytes.
- SHA-256 `7b44e84403fbb3faee15ca2d56eb8432fdf4eb68812c4460abdd20972528e825`.
  The project helper validates both the size and hash.

## Source experiment

Adapted the capture runner and its helpers from the
[previous Procmon experiment](../../2026-12-06_165429_procmon/docs/result_interpretation.md).
That experiment's captures and results document its own runs.

## Copied helpers

- `helpers/project/`

The example configuration locates the canonical DLL. Use a machine-local
`paths.ini` alongside the example if a local override is needed.

## Scripts and execution order

Run from a regular PowerShell terminal at the repository root.

```powershell
.\.venv\Scripts\python.exe -B ./experiments/windows_widevine_flicker/2026-12-06_195257_procmon_stages/capture_widevinecdm_init.py --procmon ./bin/procmon/Procmon64.exe
```

The probe uses the same Python process and CDM instance throughout the
run. It starts and stops a fresh capture around each of these calls:

1. `InitializeCdmModule_4`
2. `GetCdmVersion`
3. `CreateCdmInstance`
4. `CDM.Initialize`

Approve the UAC prompt for each capture helper. After the probe finishes
and the capture processes have exited, approve one more prompt to export
all completed PMLs to CSV. The JSONL records the earlier DLL load, host
responses, and cleanup as well as the captured calls. Procmon startup and
shutdown add time between those calls.

## Environment requirements

Windows with x64 CPython 3.10 or later and Sysinternals Process Monitor.
Close any existing Procmon session before launching the probe. Use the
same DisplayPort MST setup as the source experiment when observing a
blackout.

## Expected outputs

The JSONL stage log goes under `artifacts/<datetime>/` for every run.
Each capture is saved under that run directory as
`<stage>/<stage>.pml` and `<stage>/<stage>.csv`. The CSV is generated at
the end of the run, and the PML is retained.

