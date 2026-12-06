# Procmon capture during Widevine initialization

## Experiment identity

- Group `windows_widevine_flicker`
- Name `procmon`

## Objective

Capture process activity during the standalone Widevine CDM instance's
`Initialize()` call on the Windows DisplayPort MST setup that reproduced the
Dell U2414H blackout. Look for image loads and device I/O that can help
identify what happened around the blackout.

## Hypotheses and acceptance criteria

A relevant DLL load or device operation may occur during initialization.
Save a Procmon capture and the probe's timestamped stage log from the same
run. A usable run has both `CDM.Initialize` timestamps and records whether
either monitor blanked. Inspect event stacks for a `widevinecdm.dll` frame
where available. An empty event window leaves API and COM calls outside
Procmon's event coverage unresolved.

## Canonical inputs

- `bin/widevine/widevinecdm.dll`, Windows x64 version `4.10.3112.0`,
  size `22,970,008` bytes.
- SHA-256 `7b44e84403fbb3faee15ca2d56eb8432fdf4eb68812c4460abdd20972528e825`.
  The copied project helper validates size and hash before loading the DLL.

## Source experiment

The [initialization experiment](../../2026-12-06_151939_initialize/docs/result_interpretation.md)
reproduced the blackout and supplied the local copy of `initialize.py` and
its project helper. The [DLL analysis](../../2026-12-06_161953_dll_eda/docs/result_interpretation.md)
identified the instance method and documented candidate APIs and imports.

## Copied helpers

- `helpers/project/`

The bundled `paths.example.ini` resolves the canonical DLL. A machine-local
`paths.ini` can override it when needed.

## Scripts and execution order

1. From an elevated PowerShell session at the repository root, run the
   capture script. Close any existing Procmon session first. The script checks
   for an existing session because Procmon's `/Terminate` command stops all
   instances.

   ```powershell
   & ./experiments/windows_widevine_flicker/2026-12-06_165429_procmon/capture.ps1 `
       -Procmon ./bin/procmon/Procmon64.exe -Python ./.venv/Scripts/python.exe -Mode test
   ```

2. Observe both monitors during the probe. The script starts the native
   capture, waits for Procmon to become ready, runs `initialize.py` with
   interface 11 and its default observation pauses, stops the capture, and
   prints the PML size in bytes.
3. Use `-Mode real` for the real capture. Both modes use the same capture
   procedure and differ in output location.

For a manual run, `initialize.py --wait-for-enter` displays the probe PID and
pauses before Widevine loads. The capture script starts the probe directly.

[Procmon documentation](https://learn.microsoft.com/en-us/sysinternals/downloads/procmon)

## Environment requirements

Windows with x64 CPython 3.10 or later, Sysinternals Process Monitor, and the
same Dell U2414H DisplayPort MST topology as the source experiment. Record the
Procmon version and display setup with the capture.

## Expected outputs

Keep the original `.pml` and the probe's generated `*_initialize.jsonl` in
`artifacts/test/<datetime>/` for test runs and directly in `artifacts/real/`
for real runs. Retain the capture in native PML format and record its size
before deciding whether to export it. After execution, record what the
capture establishes in `docs/result_interpretation.md`.

