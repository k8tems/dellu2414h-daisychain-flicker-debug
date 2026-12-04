# Result interpretation

## Review status

Reviewed for both DP Out cable conditions. This interpretation covers:

`artifacts/2026-12-04_184548_dp_out_connected/`

`artifacts/2026-12-04_191408_dp_out_disconnected/`

These artifact directory names were shortened after capture so the experiment
could be transferred and extracted on another PC without exceeding path-length
limits. The removed suffixes were `_171999+0900` and `_265874+0900`,
respectively. This was a transport-only rename: the artifact contents were not
regenerated, and each `run.json` retains the original timezone-aware
`started_at` timestamp and DP Out state.

## Environment and initial state

The display adapter was an NVIDIA GeForce RTX 3060 using the `nouveau` kernel
driver. Before DP 1.2 was enabled, Linux exposed one connected and enabled
DisplayPort connector, `card1-DP-1`. Its 256-byte EDID was readable, GNOME
identified it as a Dell U2414H with serial `W3XDX426169L`, and the active mode
was 1920x1080 at 60 Hz. Connector modes, EDID, DRM atomic state, and GNOME state
all completed successfully in approximately half a second each.

The continuous kernel log already contained repeated nouveau
`scanoutpos query failed` messages before the operator enabled DP 1.2. Their
presence is therefore not evidence that DP 1.2 created that condition, although
the messages continued throughout the run.

## DP 1.2 enable phase

Enabling DP 1.2 caused a real and immediate MST topology transition:

- The kernel identified a DisplayPort branch with OUI `00-80-e1`, device ID
  `Dp4320`, and software revision `5.40`.
- The original `DP-1` connector changed from connected to disconnected.
- The MST topology reported one input and two output ports.
- Linux created `DP-3` and `DP-4`, generated hotplug events for both, and
  changed both from unknown to connected.
- The kernel initially read Dell U2414H EDID/ELD information through both MST
  ports. The post-enable connector snapshot reported `DP-3` and `DP-4` as
  connected, with `DP-4` enabled and `DP-3` disabled.

The transition then degraded during remote MST I2C reads. The kernel recorded
two `drm_dp_mst_wait_tx_reply` timeouts: one while reading 128 bytes through
port 1 and another while reading through port 2. It also recorded four
`sideband msg set header failed 16` messages and one nouveau GSP control-command
failure (`ctrl cmd 0x00731341`, status `0x00000065`). These events establish a
failure in the host/branch MST communication path during topology and remote
EDID handling. They do not, by themselves, distinguish a monitor/branch defect
from a nouveau or GPU-firmware interaction problem.

After the transition, basic sysfs attributes remained responsive: connector
inventory, status, and enabled state completed in less than a second. In
contrast, all of the following independently hit the configured 20-second
timeout:

- reading connector modes, blocked at `card1-DP-1`;
- reading EDID metadata;
- reading EDID bytes, blocked at `card1-DP-1`;
- reading the DRM atomic-state debugfs file; and
- asking GNOME for its logical-display state.

Because SSH and the simpler connector queries continued to work, this was not a
whole-system or network outage. The evidence instead shows a partial display
stack stall affecting connector probing, EDID/mode access, DRM state access, and
GNOME's display query after MST activation.

## Hidden DP 1.2 disable phase

The operator reported that both monitors remained in power-save mode after DP
1.2 was disabled using the hidden method. The machine evidence agrees that no
host-visible recovery occurred:

- The DRM udev log contains no event during the entire hidden-disable window.
- The kernel log contains no MST, AUX, EDID, branch, port, or sideband activity
  during that window; it contains only the already-repeating nouveau vblank and
  scanout-position messages.
- The outputs and process statuses of all eleven command collectors were
  identical before and after hidden disable.
- Linux still reported `DP-1` disconnected, `DP-3` and `DP-4` connected, and
  `DP-4` enabled.
- The same five modes/EDID/atomic-state/GNOME queries continued to time out.

This proves that the hidden disable did not generate a host-observed hotplug or
MST teardown and did not restore the Linux display stack during the observed
interval. It does not prove that the monitor failed to change its internal menu
setting; the setting may have changed without producing the notification or
link transition needed for host recovery.

## Conclusions

1. With DP Out connected, enabling DP 1.2 caused Linux to enter MST mode and
   discover two U2414H endpoints, so initial branch discovery was successful.
2. MST sideband/remote-I2C communication subsequently failed, including two
   remote EDID-read reply timeouts and four malformed/unusable sideband-header
   reports.
3. The system then remained partially wedged: lightweight connector attributes
   worked, while modes, EDID, DRM atomic state, and GNOME display-state queries
   blocked until timeout.
4. Hidden-method DP 1.2 disable produced no host-visible topology event and no
   recovery. This matches the direct observation that both monitors remained in
   power-save mode.
5. The capture localizes the observed failure to the MST transition and
   host/branch communication path, but does not yet isolate responsibility
   between the U2414H MST branch/firmware, nouveau, and the RTX 3060 firmware.

## DP Out connected versus disconnected

Both conditions produced the same high-level failure after DP 1.2 enable: the
original `DP-1` connector became disconnected, the MST connector appeared, and
the modes, EDID metadata, EDID bytes, DRM atomic-state, and GNOME collectors all
timed out. Hidden-method DP 1.2 disable produced no DRM udev event or recovery
in either condition.

The discovered topology differed as expected. With DP Out connected, both
`DP-3` and `DP-4` appeared connected and `DP-4` was enabled. With DP Out
disconnected, only `DP-3` appeared connected and enabled; `DP-4` remained
disconnected and disabled.

The detailed enable-phase failures also differed. With DP Out connected, the
kernel recorded two MST remote-I2C reply timeouts, four sideband-header failures,
and one nouveau GSP control-command failure. None of those explicit failures
appeared during DP 1.2 enable with DP Out disconnected, although the same five
post-enable command collectors still timed out.

Therefore, the downstream connection adds observable MST communication errors,
but it is not required for the blackout and partial display-stack stall. The
shared failure may occur earlier or elsewhere in the DP 1.2/MST transition,
while the attached downstream endpoint creates additional failing traffic.

## Capture-quality notes

The delayed command snapshots did eventually finish, including
`disable_dp12_hidden/end.json`. Each affected snapshot took roughly 100 seconds
because five independent collectors timed out sequentially. The continuous-log
process return codes are `1` because the controller intentionally terminated
the two long-running SSH streams after each phase; both logger stderr files are
empty, and the logs contain the expected capture data.

Because the stall also occurs with DP Out disconnected, it cannot be attributed
solely to the downstream cable or second monitor. Reproducing the same
transition with the proprietary NVIDIA driver or another GPU would help
separate nouveau/GPU effects from monitor branch behavior.
