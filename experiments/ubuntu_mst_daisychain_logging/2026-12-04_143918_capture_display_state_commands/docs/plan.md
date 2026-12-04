# Plan: Capture Display State Commands

## Experiment identity

- Group: `ubuntu_mst_daisychain_logging`
- Name: `capture_display_state_commands`

## Motivation and prior observation

This experiment is motivated by a rough exploratory Ubuntu test conducted with
ChatGPT outside this repository's controlled project and experiment workflow.
That earlier activity was not run by this experiment, and its observations were
not originally captured as repository artifacts. They are user-reported prior
context, not evidence produced by this experiment.

In that rough test, a single Dell U2414H was connected through DisplayPort with
no downstream monitor attached. DisplayPort video worked with DP 1.2 disabled.
Enabling DP 1.2 caused the DisplayPort image to disappear and the monitor to
enter power-saving mode. After HDMI was connected to regain a visible desktop,
GNOME represented the failed DisplayPort path as a 640x480 `Unknown Display`.
That small logical display appeared as the primary display and displaced desktop
UI elements. The DRM connector was later observed as connected without readable
EDID data.

The rough test did not cleanly establish when the phantom logical display was
created because HDMI was attached before the sysfs and GNOME state were
inspected. It therefore does not prove that HDMI was irrelevant to the observed
final topology, nor does it establish whether the first failure occurred during
MST discovery, AUX or EDID communication, link training, hotplug handling, or
GNOME's interpretation of incomplete kernel state.

The purpose of the present experiment is to make that transition observable in
a controlled and reproducible way. State is collected remotely over SSH at the
beginning and end of operator-controlled blocks, without introducing HDMI merely
to inspect the desktop. The connector set, status, modes, EDID, DRM/debugfs and
atomic state, driver-specific MST data, and GNOME logical-display state can then
be compared across DP 1.2 activation and recovery. Preliminary runs on the MSI
laptop validate the collection infrastructure only; they are not evidence about
the Dell U2414H failure.

## Objective

Create and validate one shared Python collection interface for obtaining Ubuntu
DisplayPort, DRM, EDID, debugfs, MST, GNOME, and driver state over SSH. For each
DP Out cable condition, produce one state-identified artifact containing fixed
DP 1.2 enable and hidden-disable phases. Each phase combines command snapshots
taken before and after the action with continuous kernel and DRM-udev logs.

## Hypotheses and acceptance criteria

- Every configured collector runs independently and produces a JSON-serializable
  result containing its command, return code, stdout, stderr, timestamps,
  duration, timeout flag, and coarse execution status.
- A nonzero exit, timeout, or local process-launch failure in one collector does
  not suppress the remaining collectors.
- The command probe preserves a timestamped `results.json` under `artifacts/`.
- Each controller run accepts exactly one DP Out cable state and produces one
  artifact identified as `dp_out_connected` or `dp_out_disconnected`.
- Every artifact contains the fixed `enable_dp12` and `disable_dp12_hidden`
  phases in that order, with start/end snapshots, continuous kernel and DRM-udev
  logs, logger stderr, and timing metadata for each phase.
- The controller enables DRM debug logging for the run and restores the exact
  prior `drm.debug` value even after cancellation or failure.
- Unit tests cover successful output, nonzero exits, timeout serialization, and
  continuation across collector failures.
- Captured outputs are evidence for later review; this experiment does not yet
  claim that every driver-specific source is supported or assign semantic error
  classifications beyond process-level outcomes.

## Canonical inputs

- Ubuntu host reachable through the configured SSH alias.
- Live `/sys/class/drm` connector state from the RTX 3060/U2414H system.
- Optional DRM debugfs, MST, and GNOME state exposed by that host.
- Experiment-local ignored `config/connection.ini` created from
  `config/connection.example.ini`.

## Source experiment

`ubuntu_mst_daisychain_logging/2026-12-03_180254_test_displayport_mst_daisychain_on_ubuntu_desktop`

## Copied helpers

No helper packages were copied. The SSH configuration concept and block-boundary
snapshot approach were adapted from the source experiment, while the collector,
probe, controller, and tests are experiment-local implementations.

## Scripts and execution order

1. Add the Ubuntu target's static IP and `ubuntu` username to the global Windows
   SSH configuration under the alias used by this experiment.
2. Create `config/connection.ini` from the example and set that SSH alias, the
   per-command timeout, and settling interval.
3. Prepare the disposable Ubuntu target. The command interactively requests the
   initial SSH login password and the Ubuntu sudo password:

   ```powershell
   python prepare_ssh.py
   ```

4. Capture real, bounded remote command samples for review:

   ```powershell
   python test_collection_commands.py
   ```

5. After reviewing the samples, run the same fixed DP 1.2 enable/hidden-disable
   sequence once with DP Out connected and once with DP Out disconnected. Begin
   each run with DP 1.2 disabled:

   ```powershell
   python controller.py run --dp-out-state connected
   python controller.py run --dp-out-state disconnected
   ```

`collection_commands.py` exposes the single public collection function used by
both `test_collection_commands.py` and `controller.py`. Each collector runs
through a separate SSH invocation so its stdout, stderr, exit status, and
timeout remain independent. A run's DP Out state remains fixed. The controller
first captures the `enable_dp12` phase and then `disable_dp12_hidden`; for each
phase it captures `start.json`, starts continuous `journalctl` and DRM `udevadm`
streams, prompts for the action, continues logging for
`controller.settle_seconds`, stops the streams, and captures `end.json`.

`prepare_ssh.py` is intentionally limited to appending the controller's public
key and installing the disposable live session's passwordless sudo rule. Live
connection and collector behavior are checked separately.

## Environment requirements

- Windows controller with Python and OpenSSH `ssh` on `PATH`.
- Key-based SSH authentication to the Ubuntu target.
- Ubuntu commands used by the collectors: Bash, coreutils, `find`, `base64`,
  `sha256sum`, `lspci`, and optionally `gdctl`.
- Noninteractive sudo for DRM debugfs collectors, `journalctl`, `udevadm`, and
  read/write access to `/sys/module/drm/parameters/debug`. A continuous-logging
  preflight or setup failure aborts the run rather than producing a false gap.
- The controller must be run in an interactive terminal.

## Expected outputs

```text
artifacts/
├── YYYY-MM-DD_HHMMSS_microseconds_offset_test_collection_commands/
│   └── results.json
├── YYYY-MM-DD_HHMMSS_microseconds_offset_dp_out_connected/
    ├── run.json
    ├── enable_dp12/
    │   ├── start.json
    │   ├── kernel-live.log
    │   ├── kernel-live.stderr.log
    │   ├── drm-udev.log
    │   ├── drm-udev.stderr.log
    │   ├── continuous_logging.json
    │   └── end.json
    └── disable_dp12_hidden/
        ├── start.json
        ├── kernel-live.log
        ├── kernel-live.stderr.log
        ├── drm-udev.log
        ├── drm-udev.stderr.log
        ├── continuous_logging.json
        └── end.json
└── YYYY-MM-DD_HHMMSS_microseconds_offset_dp_out_disconnected/
    ├── run.json
    ├── enable_dp12/
    │   └── ...same phase files...
    └── disable_dp12_hidden/
        └── ...same phase files...
```

The JSON embeds raw textual command output. EDID bytes are represented as
base64 alongside a separate metadata collector containing byte counts and
SHA-256 hashes. If later samples show that any source is too large for bounded
JSON capture, a successor experiment should move that source into an adjacent
artifact file and retain only its path, size, and hash in the manifest.

