# HDMI hotplug log interpretation

## Run reviewed

This interpretation covers:

```text
artifacts/2026-12-03_085222_hdmi_disconnect_reconnect/
```

The run README reports `Status: complete`. The capture started at
2026-12-03 08:52:22 +0000, ended at 08:52:48 +0000, and restored the previous
`drm.debug` value of `0`.

The retained archive and SHA-256 sidecar were also checked after the run. The
calculated archive hash matched the sidecar:

```text
0da76ddc4780d775a22fa32cb565776ea8b0348e95500f16d59f5cc4e3e3dead
```

## Capture completeness

Both phases contain the expected files:

```text
disconnect/
├── kernel-live.log
├── drm-udev.log
└── timing.txt

reconnect/
├── kernel-live.log
├── drm-udev.log
└── timing.txt
```

The disconnect phase ran from 08:52:24.483156570 to 08:52:35.108843167 +0000.
The reconnect phase ran from 08:52:35.130242999 to 08:52:48.008844095 +0000.
All phase files are nonempty.

No lines matching common error indicators such as `error`, `failed`,
`timeout`, `warning`, `oops`, `hang`, or `fault` were found in either live
kernel log.

## Disconnect phase

The DRM udev log contains one kernel `change` event for DRM card 1 with:

```text
HOTPLUG=1
CONNECTOR=596
```

The corresponding kernel log identifies connector 596 as `HDMI-A-1` and
records a clear state transition:

```text
status updated from connected to disconnected
```

The subsequent messages show the expected consequences of HDMI removal:

- the connector is linked to `NOCRTC`;
- routing for `HDMI-A-1` is disabled; and
- the HDMI audio codec is disabled.

These are direct observations from the captured logs and support the conclusion
that the disconnect phase successfully captured physical HDMI removal.

## Reconnect phase

The DRM udev log contains one new kernel `change` event for the same DRM card
and connector, again with `HOTPLUG=1`.

The corresponding kernel log records:

```text
ELD monitor DELL U2414H
status updated from disconnected to connected
```

The log then enumerates the U2414H's display modes, links `HDMI-A-1` to the HDMI
display pipeline, enables the connector's CRTC, and enables the HDMI audio
codec. These are direct observations supporting the conclusion that the
reconnect phase successfully captured rediscovery and reactivation of the Dell
U2414H.

## Interpretation

The experiment met its workflow objective:

- the local controller and remote capture protocol separated disconnect and
  reconnect into distinct logging phases;
- each physical action generated a corresponding DRM hotplug event;
- the kernel logs recorded the expected connector state transition and display
  reconfiguration; and
- packaging, transfer, checksum verification, and extraction completed.

This demonstrates that the experiment workflow can capture and preserve Linux
DRM/KMS activity associated with an external-display hotplug cycle.

## Evidence boundary

The active external connection was HDMI through the laptop's Intel `i915`
display controller. This run did not exercise DisplayPort, DisplayPort link
training for the U2414H, MST topology discovery, an MST branch device, or a
daisy chain. It therefore provides no direct evidence about the reported Dell
U2414H DisplayPort MST flicker.

The run is useful as validation of the logging and artifact workflow that will
later be applied to the actual DisplayPort MST topology.

## Logging caveat

`journalctl -f` emits a small pre-roll of recent journal messages when it starts.
Consequently, the beginning of a phase's `kernel-live.log` can include a few
messages that predate that phase. The HDMI transitions themselves remain
unambiguous because each phase contains one matching DRM udev hotplug event and
an explicit connector state transition.

For future experiments, starting the live kernel follower with `-n 0` would
exclude preexisting journal lines:

```bash
journalctl -kf -n 0 -o short-monotonic
```
