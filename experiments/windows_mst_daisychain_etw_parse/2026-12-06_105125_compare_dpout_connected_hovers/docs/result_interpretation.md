# DP Out connected hover comparison

The clearest difference from normal hovers `001` and `005` was a cluster of
DxgKrnl output-protection and Plug and Play events in each of the three
symptomatic hovers. Windows and NVIDIA polling continued to show both
display paths throughout. VSync interrupt records for Windows target `4612` stayed
regular in all four hovers. Target `4613` had gaps even in the normal hover,
with the longest gap on `011`. These are candidate signals for comparison
with the video, whose symptom frames have yet to be aligned to the trace.

## Inputs and timing

The comparison uses the DP Out connected run `2026-12-05_134808_977399_dpout_connected`.
The control was `001` as requested. The time origin for each step is its
own “Hover now” cue. ETW comparisons cover `[-3 s, +8 s)`, and the counts
below cover the first eight seconds after each cue. Polling observations
cover the full recorded step. The ETL headers report zero lost events and
zero lost buffers for all four captures, and all decoded graphics events
had timestamps. The converter anchored the decoded XML timestamps to the
ETL header's FILETIME.
[Run metadata](../../2026-12-05_081933_capture_display_actions/artifacts/2026-12-05_134808_977399_dpout_connected/run.json) · [Video-review annotations](../../2026-12-05_081933_capture_display_actions/artifacts/2026-12-05_134808_977399_dpout_connected/annotations.yaml) ·
[Comparison inputs and polling summary](../artifacts/comparison_inputs.json)

| Step | Graphics trace | Timing | Display state | NVIDIA telemetry |
| --- | --- | --- | --- | --- |
| `001_thumbnail` | [ETL](../../2026-12-05_081933_capture_display_actions/artifacts/2026-12-05_134808_977399_dpout_connected/001_thumbnail/graphics.etl) | [Cue marker](../../2026-12-05_081933_capture_display_actions/artifacts/2026-12-05_134808_977399_dpout_connected/001_thumbnail/action_marker.json) | [Windows polling](../../2026-12-05_081933_capture_display_actions/artifacts/2026-12-05_134808_977399_dpout_connected/001_thumbnail/display_state.jsonl) | [NVIDIA polling](../../2026-12-05_081933_capture_display_actions/artifacts/2026-12-05_134808_977399_dpout_connected/001_thumbnail/nvidia.jsonl) |
| `007_thumbnail` | [ETL](../../2026-12-05_081933_capture_display_actions/artifacts/2026-12-05_134808_977399_dpout_connected/007_thumbnail/graphics.etl) | [Cue marker](../../2026-12-05_081933_capture_display_actions/artifacts/2026-12-05_134808_977399_dpout_connected/007_thumbnail/action_marker.json) | [Windows polling](../../2026-12-05_081933_capture_display_actions/artifacts/2026-12-05_134808_977399_dpout_connected/007_thumbnail/display_state.jsonl) | [NVIDIA polling](../../2026-12-05_081933_capture_display_actions/artifacts/2026-12-05_134808_977399_dpout_connected/007_thumbnail/nvidia.jsonl) |
| `008_thumbnail` | [ETL](../../2026-12-05_081933_capture_display_actions/artifacts/2026-12-05_134808_977399_dpout_connected/008_thumbnail/graphics.etl) | [Cue marker](../../2026-12-05_081933_capture_display_actions/artifacts/2026-12-05_134808_977399_dpout_connected/008_thumbnail/action_marker.json) | [Windows polling](../../2026-12-05_081933_capture_display_actions/artifacts/2026-12-05_134808_977399_dpout_connected/008_thumbnail/display_state.jsonl) | [NVIDIA polling](../../2026-12-05_081933_capture_display_actions/artifacts/2026-12-05_134808_977399_dpout_connected/008_thumbnail/nvidia.jsonl) |
| `011_thumbnail` | [ETL](../../2026-12-05_081933_capture_display_actions/artifacts/2026-12-05_134808_977399_dpout_connected/011_thumbnail/graphics.etl) | [Cue marker](../../2026-12-05_081933_capture_display_actions/artifacts/2026-12-05_134808_977399_dpout_connected/011_thumbnail/action_marker.json) | [Windows polling](../../2026-12-05_081933_capture_display_actions/artifacts/2026-12-05_134808_977399_dpout_connected/011_thumbnail/display_state.jsonl) | [NVIDIA polling](../../2026-12-05_081933_capture_display_actions/artifacts/2026-12-05_134808_977399_dpout_connected/011_thumbnail/nvidia.jsonl) |

## Output protection and Plug and Play

The three symptomatic steps each recorded 27 Output Protection Manager
(OPM) events, 54 internal IOCTL dispatch records, and four Plug and Play
dispatch records. The original control (`001`) and all four pre-cue
intervals had zero records in these three groups. All OPM records in the three bursts
had process ID `22536`, thread ID `22356`, and `Status=0x0`.

A follow-up scan used `005_thumbnail`, annotated “normal hover,” as a
second control for HDCP activity. Across all 508,955 DxgKrnl records in
that step, including the pre-cue interval, the scan found zero HDCP or
OPM events and zero matching Plug and Play or internal IOCTL dispatch
records. The table includes this follow-up result.
[Second control ETL](../../2026-12-05_081933_capture_display_actions/artifacts/2026-12-05_134808_977399_dpout_connected/005_thumbnail/graphics.etl)

| Step | First protected output created, target `4612` | Second protected output created, target `4613` | Last protected output destroyed |
| --- | ---: | ---: | ---: |
| `001` | None | None | None |
| `005` | None | None | None |
| `007` | +1.110 s | +1.386 s | +1.682 s |
| `008` | +1.014 s | +1.062 s | +1.130 s |
| `011` | +1.309 s | +1.357 s | +1.429 s |

The creation records supply the `VidPnTargetId` and
`DriverProtectedOutputHandle`. Matching subsequent records by that handle
shows that each output received `OPMSetProtectionLevel` with type `8`,
level `1` (HDCP on), followed by type `32`, level `2` (HDCP with Type 1
restriction). The type and level constants match the installed Windows
SDK 10.0.26100.0 `shared/d3dkmdt.h`. These records describe the driver API
operations. The capture did not measure HDCP signaling over DisplayPort.
[Timestamped OPM and dispatch payloads](../artifacts/output_control_events.csv) ·
[Microsoft OPM driver interface](https://learn.microsoft.com/en-us/windows-hardware/drivers/display/using-the-opm-ddi) ·
[Microsoft protection types](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/d3dkmdt/ne-d3dkmdt-_dxgkmdt_opm_protection_type)

The Plug and Play starts immediately before the two output creations in
each sequence carry `0x1B07` at the start of the logged stack location,
consistent with a Plug and Play query for device relations. These events
accompanied the protected-output activity without a sampled topology
change. The diagnostic search found no VidPn timing or hotplug/video-mode
events in the four hover windows.
[Microsoft Plug and Play minor codes](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/plug-and-play-minor-irps) ·
[Display diagnostics](../artifacts/diagnostic_events.csv)

None of the three OPM sequences overlapped a VSync interrupt gap of
25 ms or longer on either target. In particular, the roughly 700 ms
gap on `011` began more than five seconds after its OPM sequence ended.
Output protection is a candidate for a frame-aligned comparison because
the sequence occurred in all three symptomatic steps and was absent from
both normal controls. Causality and the sequence's specificity across
other normal hovers remain open.
[Individual VSync gaps](../artifacts/vsync_gaps.csv)

## VSync and presentation

Counts and intervals use the DxgKrnl `VSyncInterrupt` task
(`181/0/10/0` as ID/version/task/opcode), split by the payload's
`VidPnTargetId`. The hexadecimal IDs `0x1204` and `0x1205` match Windows
targets `4612` and `4613`. Target `4612` occupied the Windows desktop to
the left of `4613`. The annotation labels “monitor 1” and “monitor 2” have
no verified mapping to these IDs.

| Step and annotation | Target `4612` interrupts / longest gap | Target `4613` interrupts / longest gap | Longest gap on `4613`, relative to cue | DWM render starts / DxgKrnl Present events |
| --- | ---: | ---: | --- | ---: |
| `001` normal | 480 / 16.92 ms | 432 / 283.42 ms | +2.384 to +2.667 s | 216 / 237 |
| `007` lagged flicker first on monitor 1, then on monitor 2 | 480 / 16.86 ms | 435 / 533.27 ms | +0.069 to +0.603 s | 173 / 183 |
| `008` immediate flicker | 480 / 16.90 ms | 370 / 416.59 ms | +2.365 to +2.782 s | 171 / 177 |
| `011` black out screen 1, flicker screen 2 | 480 / 16.91 ms | 382 / 699.89 ms | +6.714 to +7.414 s | 247 / 349 |

The longest gaps in the table are between consecutive events whose
endpoints are both in the eight-second window. The corresponding
`VSyncDPC` and `VSyncDPCMultiPlane` cadence shows the same pattern.
`007` had a longer maximum gap than `001` and almost the same event
count. `008` had the fewest target `4613` interrupts. `011` had the
longest interval and more Present and render events than the control.
The visual symptom times are unknown, so the longer gaps cannot be
assigned to symptom onset or duration. Host VSync event timing also
does not establish what the panels displayed.
[VSync cadence](../artifacts/vsync_cadence.csv) ·
[Individual VSync gaps](../artifacts/vsync_gaps.csv) ·
[Descriptor counts](../artifacts/descriptor_counts.csv) ·
[Display activity by 100 ms](../artifacts/display_activity_100ms.csv) ·
[Provider totals by 100 ms](../artifacts/activity_100ms.csv)

## Windows and NVIDIA polling

All four steps kept the same sampled Windows targets and NVIDIA topology
and reported link state. Both targets stayed at 1920×1080, 60 Hz, and
NVIDIA reported two active MST displays. Neither poller recorded a failed
sample in the four steps. The maximum gaps below measure time between
NVIDIA poll starts.

| Step | Sampled nonzero NVIDIA decoder activity | Largest NVIDIA polling gap |
| --- | --- | ---: |
| `001` | 2% from +1.80 to +2.20 s | 121 ms |
| `007` | 2–6% from +1.80 to +2.72 s | 603 ms, from +1.105 to +1.709 s |
| `008` | 2% from +1.81 to +2.21 s | 193 ms |
| `011` | 2–7% from +1.91 to +3.31 s | 192 ms |

The immediate-flicker hover and the control had nearly identical sampled
decoder activity. The longer polling gap on `007` limits what NVIDIA
polling can say about that interval. [Polling summary](../artifacts/comparison_inputs.json)
