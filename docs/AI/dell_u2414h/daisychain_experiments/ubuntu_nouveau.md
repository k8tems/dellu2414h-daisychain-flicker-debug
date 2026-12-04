# Ubuntu nouveau MST initialization

This document summarizes the observed Dell U2414H DisplayPort 1.2 MST
initialization behavior on Ubuntu with an NVIDIA GeForce RTX 3060 using the
open-source `nouveau` kernel driver. It distinguishes captured observations
from causal interpretation.

## Evidence and topology

The primary evidence is the experiment
[`capture_display_state_commands`](../../../../experiments/ubuntu_mst_daisychain_logging/2026-12-04_143918_capture_display_state_commands/docs/result_interpretation.md),
specifically these reviewed artifacts:

- `artifacts/2026-12-04_184548_dp_out_connected/`
- `artifacts/2026-12-04_191408_dp_out_disconnected/`

For the DP Out-connected run, the physical arrangement was:

```text
RTX 3060 host
└─ DisplayPort input → first U2414H and its DP4320 MST branch
   ├─ first U2414H display endpoint
   └─ DisplayPort output → second U2414H endpoint
```

## Initial state with DP 1.2 disabled

Before DP 1.2 was enabled, Linux exposed the first monitor as `card1-DP-1`.
Its complete 256-byte EDID was readable directly over the DisplayPort AUX
channel, GNOME identified it as a Dell U2414H, and it operated at 1920x1080 at
60 Hz. The second monitor was not exposed through an MST topology.

## Initialization with DP Out connected

Enabling DP 1.2 produced the following observed sequence:

1. The kernel identified a DisplayPort branch with OUI `00-80-e1`, device ID
   `Dp4320`, and software revision `5.40`.
2. Linux cleared the MST payload-ID table and requested the branch's link
   address.
3. The branch reported one input port and two downstream output ports, with a
   device present on each output.
4. Linux enumerated the resources of both downstream paths.
5. The original non-MST connector `DP-1` changed to disconnected. Linux created
   the logical MST connectors `DP-3` and `DP-4` and generated hotplug events.
6. Through MST `REMOTE_I2C_READ` requests, Linux initially read the 128-byte
   EDID base block at offset `0x00` and the 128-byte extension block at offset
   `0x80` from both MST ports. Both endpoints were successfully identified as
   Dell U2414H monitors.
7. Linux repeated EDID probing. A later request for 128 bytes from offset
   `0x80` on MST port 1 received no valid reply before the host timeout.
8. Linux retried that request. A nouveau/NVIDIA GSP control command then failed
   (`ctrl cmd 0x00731341`, status `0x00000065`), followed by four
   `sideband msg set header failed 16` reports.
9. A later `REMOTE_I2C_READ` through MST port 2 also timed out.
10. Basic connector inventory, status, and enabled-state queries remained
    responsive. Connector-mode, EDID, DRM atomic-state, and GNOME display-state
    queries instead reached their configured 20-second timeouts.

The first captured MST-specific error was therefore a missing reply to a
repeated remote EDID read, not a failure of initial branch discovery or the
first EDID reads. The evidence localizes the observed failure to the MST
transition and host/branch communication path, but does not identify whether
the cause resides in nouveau, NVIDIA GSP firmware, the DP4320 branch or its
firmware, the monitor's board-level implementation, or an interaction among
them.

After the operator disabled DP 1.2 using the hidden method, neither monitor
recovered. Linux observed no hotplug event or MST teardown and retained the
same partially stalled display state during the capture interval.

## Difference with DP Out disconnected

With DP Out disconnected, Linux exposed only one connected MST endpoint:
`DP-3` was connected and enabled, while `DP-4` was disconnected and disabled.
The explicit remote-I2C reply timeouts, sideband-header failures, and GSP
control-command failure recorded in the connected run did not appear.

Despite that difference, enabling DP 1.2 still produced the same high-level
buggy initialization outcome: the original `DP-1` connector became
disconnected, the display blacked out, and the same mode, EDID, DRM
atomic-state, and GNOME queries timed out. Hidden DP 1.2 disable again produced
no host-visible recovery.

DP Out being connected is therefore **sufficient to reproduce the buggy
initialization behavior, but it is not necessary**. The downstream connection
adds observable MST traffic and communication errors; the shared blackout and
partial display-stack stall can occur without the second monitor or its cable.

