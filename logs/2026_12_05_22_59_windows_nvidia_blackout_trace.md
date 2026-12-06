# Windows NVIDIA blackout trace

## Capture and comparison

With the U2414H's DP Out disconnected, start with DP 1.2 off, enable it
through the monitor OSD, capture individual Netflix thumbnail hovers, and
then disable DP 1.2. Each step records DxgKrnl and Dwm-Core ETW and polls
Windows display state and NVIDIA telemetry at 100 ms intervals. Windows
Event Logs were exported for the full run and all four exports were empty.

Use the camera-review notes to identify the reported blackout on `005`.
Compare its Parquet traces with `002` and `003`, which both had decoder
activity and no reported symptom. The comparison spans three seconds before
to eight seconds after the “Hover now” cue. The first black video frame has
yet to be aligned to ETW.

[Capture plan](../experiments/windows_mst_daisychain_etw_parse/2026-12-05_081933_capture_display_actions/docs/plan.md) ·
[Run annotations](../experiments/windows_mst_daisychain_etw_parse/2026-12-05_081933_capture_display_actions/artifacts/2026-12-05_135649_682055_dpout_disconnected/annotations.yaml) ·
[ETW comparison](../experiments/windows_mst_daisychain_etw_parse/2026-12-05_150853_compare_thumbnail_blackout/docs/result_interpretation.md)

## Blackout findings

The polling and ETW comparison found no reliable signature that separated
the reported blackout from normal hovers. The sampled display path and
NVIDIA link state stayed stable. DWM render counts varied, and the visible
blackout has no exact timestamp to tie to that variation.

**Host-side VSync interrupts continued at about 60 Hz throughout the
blackout hover window.** Each hover recorded 480 `VSyncInterrupt` events in
the eight seconds after the cue. The longest interval was 16.79 ms on the
blackout hover (`005`), 16.91 ms on `002`, and 16.92 ms on `003`. Neither
`002` nor `003` had a reported symptom.
[VSync cadence](../experiments/windows_mst_daisychain_etw_parse/2026-12-05_150853_compare_thumbnail_blackout/artifacts/vsync_cadence.csv)

In a separate check, we used DP 1.2 enable as a reference for a known
display-path change. The screen went black during hover `005`, and its
trace contained none of the VidPn timing or hotplug events recorded during
DP 1.2 enable.

For future firmware reverse engineering, keep monitor-side handling of
vertical sync timing in scope. One working hypothesis is that VSync
timing or the monitor's handling of it could directly contribute to
flickering even while host-side VSync interrupts remain regular. The trace
records the GPU's interrupts. It does not show how the monitor received or
processed the timing, and the flicker trace has yet to be compared with
the controls.

## DP 1.2 enable and disable

Times are relative to F8, pressed before changing the OSD setting.
Polling times are the first samples that showed a state.

### Enable (`000_dp12_enable`)

| Time after F8 | Source | Observation |
| --- | --- | --- |
| +1.216 s | DxgKrnl ETW | Start of a 1.578 s gap between recorded `VSyncInterrupt` events. |
| +1.268 s | Windows and NVIDIA polling | One Windows display query returned `WinError 31`. NVIDIA began returning an empty connected-display list. |
| +1.537, +2.582, +2.779 s | DxgKrnl ETW | `SetTimingsFromVidPn` events. The second set `TopologyChangeSource=1`. |
| +2.493 s | DxgKrnl ETW | Hotplug/video-mode event with `PerfTrack_Uniqueness_Id=4612`. |
| +2.576 s | Windows and NVIDIA polling | Windows switched from target `4353` to `4612`, and NVIDIA reported an active MST display. |

### Disable (`016_dp12_disable`)

| Time after F8 | Source | Observation |
| --- | --- | --- |
| +1.253 s | NVIDIA polling | First sample showing the original non-MST display path. |
| +1.253 s | Windows polling | One display query returned `WinError 31`. |
| +1.955 s | Windows polling | The next sample showed the original target `4353` at 1920×1080, 60 Hz. |

The enable and disable steps show host-visible display reconfiguration.
They have yielded no lead for the hover blackout so far. The event-level
comparison used the enable trace. The disable findings above are from
polling.

## Low-priority follow-ups

- **DP Out connected.** This experiment did not test that topology. Low
  priority because the reported blackout already occurred with DP Out
  disconnected. A connected capture could still show different behavior.
- **Flicker versus normal hover.** The polling review of the reported
  flicker on `007` found no sampled path or link-state change. Its ETW
  events have yet to be compared with the normal hovers. A video timestamp
  for the flicker would help align that comparison.

Fold the findings into the Windows NVIDIA documentation after reviewing
the follow-ups.
