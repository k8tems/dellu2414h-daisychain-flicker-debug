# HDCP investigation retrospective

The clue was already in the Netflix thumbnail-hover comparison. On the
Dell U2414H DisplayPort MST setup, the flicker and blackout captures showed
HDCP-enable requests on both display targets. The normal controls showed
none. I then spent hours prompting and tracing Widevine initialization
through `dxva2.dll` before decoding an HDCP-enable request in the parameters
to `IOPMVideoOutput::Configure`.
[ETW comparison](../experiments/windows_mst_daisychain_etw_parse/2026-12-06_105125_compare_dpout_connected_hovers/docs/result_interpretation.md#output-protection-and-plug-and-play) · [Debugger findings](../experiments/windows_widevine_flicker/2026-12-06_215914_analyze_returned_vtable/docs/result_interpretation.md)

In hindsight, I could have started by reading how Windows Output
Protection Manager (OPM) requests HDCP and asking AI to write a small
Python probe. The probe could establish an OPM session for one display and
send one HDCP-enable command independently of Netflix and Widevine.
Testing whether that alone reproduced the flicker could have saved hours
of following the calls in ASM. The probe now reaches the point immediately before
`Configure`. The standalone flicker test remains pending.
[Standalone probe and validation](../experiments/windows_widevine_flicker/2026-12-06_223057_standalone_hdcp_enable/docs/result_interpretation.md)
