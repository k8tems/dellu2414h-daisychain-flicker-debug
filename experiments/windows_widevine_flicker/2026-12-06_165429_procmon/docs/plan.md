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
reproduced the blackout. This experiment adapted its `initialize.py` into
`capture_widevinecdm_init.py` and copied its project helper.
The [DLL analysis](../../2026-12-06_161953_dll_eda/docs/result_interpretation.md)
identified the instance method and documented candidate APIs and imports.

## Copied helpers

- `helpers/project/`

The bundled `paths.example.ini` resolves the canonical DLL. A machine-local
`paths.ini` can override it when needed.

## Scripts and execution order

1. From a regular PowerShell session at the repository root, run the
   capture script and approve the UAC prompt for the Procmon helper. Close
   any existing Procmon session first. The helper checks for an existing
   session because Procmon's `/Terminate` command stops all instances.

   ```powershell
   & ./experiments/windows_widevine_flicker/2026-12-06_165429_procmon/capture.ps1 `
       -Procmon ./bin/procmon/Procmon64.exe -Python ./.venv/Scripts/python.exe -Mode test
   ```

2. Observe both monitors during the probe. The interface 11 probe runs under
   the caller's privileges. It loads the DLL and creates the CDM instance
   before starting Procmon. Once Procmon is ready, the probe calls the
   instance's `Initialize()` method and then stops the capture. It services
   queued host responses and destroys the instance afterward. If it still
   needs the initialization result, it waits up to five seconds for it.
   The JSONL includes stage markers for the full probe and the script prints
   the PML size in bytes.
3. Use `-Mode real` for the real capture. Both modes use the same capture
   procedure and differ in output location.
4. To export after the capture closes, add `-Export csv` or `-Export xml`
   to the PowerShell command. When calling `capture_widevinecdm_init.py`
   directly with `--procmon`, use `--export csv` or `--export xml`. CSV contains event
   rows. XML uses Procmon's `/SaveAs1` to include call stacks.

For a manual run, `capture_widevinecdm_init.py --wait-for-enter` displays the probe PID
and pauses before Widevine loads. Automated capture starts the probe
directly. Before starting Procmon, the runner writes a temporary PMC with
an include rule for the Python probe's PID and enables **Drop Filtered
Events**. The helper loads that configuration before capture. The PML contains
events attributed to the probe PID, which is also recorded in the JSONL.
Activity attributed to other processes, including system-wide driver loads,
falls outside this capture.

[Procmon documentation](https://learn.microsoft.com/en-us/sysinternals/downloads/procmon)

## Environment requirements

Windows with x64 CPython 3.10 or later, Sysinternals Process Monitor, and the
same Dell U2414H DisplayPort MST topology as the source experiment. Record the
Procmon version and display setup with the capture.

## Expected outputs

Keep the original `.pml`, probe's `*_initialize.jsonl`, and any requested
export in `artifacts/test/<datetime>/` for test runs and
`artifacts/real/<datetime>/` for real runs. The default saves the native PML and stage
log. An export uses the PML's base filename and the requested extension.
After execution, record what the capture establishes in
`docs/result_interpretation.md`.

