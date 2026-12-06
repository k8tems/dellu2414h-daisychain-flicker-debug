# Widevine initialization experiment

## Experiment identity

- Group `windows_widevine_flicker`
- Name `initialize`

## Objective

Determine whether initializing the supplied Widevine CDM in a standalone
Windows process is enough to reproduce the Dell U2414H flicker observed
when calling `access.createMediaKeys()` in the browser. Record the first
stage associated with a visible flicker.

## Hypothesis and acceptance criteria

A direct CDM startup may trigger the flicker with the same DisplayPort MST
topology. Record which panel flickers and the closest timestamped stage.
Treat a null factory result, failed initialization callback, or native
exception as an incomplete run. A successful run without flicker applies to
this standalone host. Chromium uses a sandboxed service, browser-provided
callbacks, and, in applicable builds, host verification. Those differences
limit what a negative result can say about the browser path.

The prior [Windows hover capture](../../../windows_mst_daisychain_etw_parse/2026-12-06_105125_compare_dpout_connected_hovers/docs/result_interpretation.md)
logged HDCP enable requests on both Windows display targets. This probe logs
host callbacks and visual timing. A callback log by itself does not identify
graphics-driver operations.

## Canonical input

- [User-supplied DLL](../../../../bin/widevine/widevinecdm.dll) at
  `bin/widevine/widevinecdm.dll`
- PE architecture x64, file and product version `4.10.3112.0`, size
  `22,970,008` bytes
- SHA-256 `7b44e84403fbb3faee15ca2d56eb8432fdf4eb68812c4460abdd20972528e825`
- The probe loads the file in place after size and hash validation.

## Source experiment and helpers

`helpers/project/` was copied from
`xtw100_firmware/2026-11-30_183258_opcode_9_probe_mechanism` for
repository-relative path resolution and validation. The shipped example
configuration already resolves the supplied DLL. A local `paths.ini` beside
`paths.example.ini` optionally overrides that configuration.

## Procedure

Run in a console on Windows with x64 CPython 3.10 or later and the same
physical monitor setup as the browser reproduction. From the repository root:

```powershell
uv run --no-project python -B experiments/windows_widevine_flicker/2026-12-06_151939_initialize/initialize.py
```

The probe loads the DLL, calls `InitializeCdmModule_4`, calls
`CreateCdmInstance` for `com.widevine.alpha`, then calls the CDM object's
virtual `Initialize`. Each startup stage has a three-second observation
pause by default. The probe then services callbacks for five seconds before
destroying the instance and deinitializing the module. Both durations are
configurable with `--pause` and `--observe`.

The standalone host uses the x64 CDM ABI with interface 11 by default. Use
`--interface 10` to select the other stable interface in a fresh process.
It passes false for distinctive identifiers, persistent state, and hardware
secure codecs. It reports unsupported host services as unavailable, with no
browser host verification or Windows output-protection backend. It uses no
CDM session, media data, or license. The probe exercises the native CDM
library path rather than reproducing the entire browser process.

Sources for this sequence are the [Chromium module loader](https://chromium.googlesource.com/chromium/src/+/HEAD/media/cdm/cdm_module.cc),
[instance adapter](https://chromium.googlesource.com/chromium/src/+/main/media/cdm/cdm_adapter.cc#306),
and [CDM ABI header](https://chromium.googlesource.com/chromium/cdm/+/refs/heads/main/content_decryption_module.h).

## Expected outputs

The script prints and writes UTC-timestamped stage and callback events to
a unique `artifacts/*_initialize.jsonl` file. Check for
`OnInitialized(true)` as the signal that the CDM reported success. A native
fault may leave only the last flushed event. Record visual observations
against the stage timestamps. Execution and result interpretation are pending.
