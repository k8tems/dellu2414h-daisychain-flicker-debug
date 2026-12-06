# Observe DXVA2 calls during Widevine initialization

## Experiment identity

- Group: `windows_widevine_flicker`
- Name: `dbg_dxva2_calls`

## Objective

Determine whether `dxva2!OPMGetVideoOutputsFromHMONITOR` is called during
`CDM.Initialize()`, the call that reproduced the monitor blackout in the
standalone Python probe.

## Hypothesis and acceptance criteria

The [prior Procmon capture](../../2026-12-06_195257_procmon_stages/docs/result_interpretation.md)
places the `dxva2.dll` load in `CreateCdmInstance`. Whether the OPM export is
called during instance initialization remains open. Confirm that the breakpoint
resolves before proceeding. Record any hit during `CDM.Initialize()`, its
call stack, and whether the monitor blacked out. A resolved breakpoint with
zero hits covers only the interval observed after debugger attachment.

## Canonical input and source

- `bin/widevine/widevinecdm.dll`, version `4.10.3112.0`, 22,970,008 bytes.
- SHA-256 `7b44e84403fbb3faee15ca2d56eb8432fdf4eb68812c4460abdd20972528e825`.
- The [standalone initialization experiment](../../2026-12-06_151939_initialize/docs/result_interpretation.md)
  supplied the interface 11 ABI, host behavior, and `helpers/project/`.
  The copied path helper validates the binary. Its example INI already points
  at the repository input and can be overridden with an ignored `paths.ini`.

## Execution order

Windows x64, CPython 3.10 or newer, an interactive console, and WinDbg are
required. Run from the repository root:

```powershell
uv run --no-project python experiments/windows_widevine_flicker/2026-12-06_205102_dbg_dxva2_calls/initialize.py
```

1. The probe loads the DLL, calls `InitializeCdmModule_4` and
   `CreateCdmInstance`, then prints its PID and waits for Enter.
2. Attach WinDbg to that PID, set `bu dxva2!OPMGetVideoOutputsFromHMONITOR`,
   check that it resolved with `bl`, and resume with `g`.
3. Press Enter in the probe console. If the breakpoint hits, capture the
   stack with `k` and resume with `g`.
4. After `CDM.Initialize()` returns, the probe services host requests for
   five seconds, checks `OnInitialized`, destroys the instance, and
   deinitializes the module.

## Expected outputs

The probe prints native calls and host callbacks to the console. Save any
captured debugger transcript or console output under `artifacts/`.
