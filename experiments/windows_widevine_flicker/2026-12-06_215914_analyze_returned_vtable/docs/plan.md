# Analyze the returned OPM vtable

## Experiment identity

- Group `windows_widevine_flicker`
- Name `analyze_returned_vtable`

## Objective

Locate the vtable for the first `IOPMVideoOutput` returned by
`OPMGetVideoOutputsFromHMONITOR` in the Widevine debugger run. The
[preceding experiment](../../2026-12-06_211017_standalone_opm_monitor_query/docs/result_interpretation.md)
placed the visible flicker between the first call's return and the
second call's entry.

## Inputs and environment

Use x64dbg on Windows x64 with the existing
[Widevine initialization probe](../../2026-12-06_205102_dbg_dxva2_calls/initialize.py).
Use the configured Widevine DLL from that experiment and the system
`dxva2.dll`. This experiment has no copied helpers.

## Execution and evidence

1. Attach x64dbg at the probe's console prompt. Set a stopping breakpoint
   with `bp dxva2.dll:OPMGetVideoOutputsFromHMONITOR`. If this export
   already has a logging breakpoint, change its break condition to `1`.
2. Resume x64dbg and press Enter at the probe prompt. At the API entry
   breakpoint, load and run
   [`print_returned_vtable.txt`](../print_returned_vtable.txt) in the
   Script tab.
3. The script saves the two output argument addresses from `R8` and
   `R9` and runs to the return address. At the caller, it checks the
   return location, thread, stack pointer, HRESULT, and output count.
   It then follows the array's first interface pointer and prints the
   array address, first interface pointer, and its vtable base in the
   Log tab. The debuggee remains paused at the caller.
4. After obtaining the vtable pointer, we read the eight function
   pointers from the live dump and converted them to `dxva2.dll` RVAs.
   We generated [`log_vtable_calls.txt`](../log_vtable_calls.txt) to set a
   logging breakpoint at each function address. Run it while paused,
   then resume the probe. Each hit logs the vtable slot offset and
   method name and continues execution.
5. Save a debugger log under `artifacts/`. If another breakpoint stops
   the run first, check the return-address breakpoint before resuming.

The initial measurement succeeds when a call with `S_OK` and at least
one output produces a nonzero vtable base at the caller. The
[Windows SDK declaration](https://github.com/microsoft/win32metadata/blob/main/generation/WinSDK/RecompiledIdlHeaders/um/opmapi.h#L454-L519)
defines the method slots relative to that address.
