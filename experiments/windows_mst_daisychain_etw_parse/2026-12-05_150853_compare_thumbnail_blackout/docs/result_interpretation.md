# Thumbnail hover with a reported blackout

The graphics trace for `005_thumbnail` continued to record VSync at roughly
60 Hz, like both comparison hovers. It did not show the timing and hotplug
events seen during the recorded DP 1.2 enable. This narrows the comparison
to a blackout without a recorded Windows display-path reset of that kind.
The physical panel output was observed in the video review. The cue marker
gives the comparison a shared time origin but does not locate the first
black frame.

## Inputs and alignment

The inputs are the [newest Parquet run](../../capture/2026-12-05_135649_682055_dpout_disconnected/export_summary.json)
and the corresponding [raw annotations](../../2026-12-05_081933_capture_display_actions/artifacts/2026-12-05_135649_682055_dpout_disconnected/annotations.yaml).
DP Out was disconnected. `002` and `003` were annotated `o` and selected as
comparisons because neither had a reported symptom and both had sampled
NVIDIA video-decoder activity. `005` was annotated `o blackout`.
The comparison covers three seconds before the recorded marker and eight
seconds after it. For the hovers the marker is the hover cue. For
`000_dp12_enable` it is the operator's F8 marker before changing DP 1.2.
The four selected exports report zero events lost, buffers lost, and missing
timestamps. [Input metadata](../artifacts/comparison_inputs.json)

## Event comparison

| Step | DxgKrnl VSync interrupts in the first 8 s | Longest interval between interrupts | Dwm-Core records in the first 8 s |
| --- | ---: | ---: | ---: |
| `002_thumbnail` | 480 | 16.91 ms | 13,019 |
| `003_thumbnail` | 480 | 16.92 ms | 9,905 |
| `005_thumbnail` | 480 | 16.79 ms | 7,792 |
| `000_dp12_enable` | 385 | 1,578.04 ms | 24,795 |

The three hover traces also contain 480 `VSyncDPCMultiPlane` events each in
the eight-second window. The corresponding DxgKrnl descriptors are
`181/0/10/0` for `VSyncInterrupt` and `273/4/159/0` for
`VSyncDPCMultiPlane`, listed as ID/version/task/opcode.
[VSync cadence](../artifacts/vsync_cadence.csv)

During DP 1.2 enable, the large VSync interval starts at about +1.216 s.
`SetTimingsFromVidPn` (`430/0/258/0`) appears at +1.537, +2.582, and
+2.779 s. The second record sets `TopologyChangeSource=1`.
The hotplug/video-mode task (`10000/0/10000/1`) appears at +2.493 s with
`PerfTrack_Uniqueness_Id=4612`, matching the new target seen in display
polling. Neither task appears in the three hover windows. All three hovers
record overlay plane changes (`DisplayConfigPlaneChange`). That operation
also occurs during an ordinary hover.
[Diagnostic events](../artifacts/diagnostic_events.csv)

`005` had fewer Dwm-Core records than either comparison hover. In the first
eight seconds, it had 168 `SCHEDULE_RENDER` starts, versus 243 on `002`
and 196 on `003`. All three traces had quiet Dwm-Core bins. The count
difference is descriptive because the time of the visible blackout and the
normal variation in hover content are unknown. The only post-cue descriptor
present in `005` and absent from both comparison intervals was a single
`DiscardAllocation` event at +1.063 s. Four events with that same
descriptor occur in the `003` baseline.
[Descriptor counts](../artifacts/descriptor_counts.csv) ·
[Provider activity by 100 ms](../artifacts/activity_100ms.csv)

## Event names and remaining uncertainty

The decoder saved task names under `RenderingInfo` in the payload XML, so
the names above come from the trace export. For manifest-based ETW, the
provider decode GUID, event ID, and version identify the event schema.
Task and opcode give additional context. A task name may cover several
events and can be less specific than a full event definition. The older
export's `Type` column has no direct counterpart in this Parquet schema.
The current analysis uses the preserved task and opcode instead. Local
provider enumeration returned access denied, so no independent manifest
mapping was obtained. [Microsoft EVENT_DESCRIPTOR reference](https://learn.microsoft.com/en-us/windows/win32/api/evntprov/ns-evntprov-event_descriptor)

Regular host-side VSync records cannot establish what the monitor displayed
on each refresh. The observed pattern provides no positive evidence for a
DP 1.2 enable-like mode change during the blackout. A frame-aligned video
timestamp would allow a narrower comparison of present, flip, and DWM
activity during the actual visible interruption.
