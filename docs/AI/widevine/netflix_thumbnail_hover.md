# Netflix thumbnail hover and Widevine initialization

On the Windows Dell U2414H DisplayPort 1.2 MST setup, hovering over a Netflix
thumbnail could trigger Widevine `CDM.Initialize()` and reproduce the flicker.
Calling `access.createMediaKeys()` directly also reproduced it. ETW recorded
HDCP-enable requests on both display targets in all three symptomatic hovers
and none in the two normal controls.
[Browser reproduction](../../../experiments/windows_widevine_flicker/2026-12-06_151939_initialize/docs/plan.md#objective) · [ETW comparison](../../../experiments/windows_mst_daisychain_etw_parse/2026-12-06_105125_compare_dpout_connected_hovers/docs/result_interpretation.md#output-protection-and-plug-and-play)

During standalone Widevine initialization, `dxva2.dll` returned an
`IOPMVideoOutput` interface through `OPMGetVideoOutputsFromHMONITOR`.
Widevine called **`IOPMVideoOutput::Configure`** multiple times. The flicker
appeared after the first call began. The `Configure` parameter buffer inspected
in the debugger contained `OPM_SET_PROTECTION_LEVEL` with `OPM_HDCP_ON`.
The debugger notes did not identify which call supplied that buffer.
[Debugger findings](../../../experiments/windows_widevine_flicker/2026-12-06_215914_analyze_returned_vtable/docs/result_interpretation.md)

Enabling HDCP can start authentication between the GPU and the downstream
HDCP receiver, which may be a repeater in an MST chain. The decoded parameters
establish the enable request. Whether authentication on the DisplayPort link caused the
flicker remains unverified.
[Windows driver path](https://learn.microsoft.com/en-us/windows-hardware/drivers/display/setting-the-protection-level-for-a-protected-output) · [HDCP on DisplayPort](https://www.digital-cp.com/sites/default/files/specifications/HDCP%20on%20DisplayPort%20Specification%20Rev2_3.pdf)
