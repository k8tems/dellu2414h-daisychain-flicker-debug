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
DisplayPort, DRM, EDID, debugfs, MST, GNOME, and driver state over SSH. Use the
same interface to capture reviewable command samples and start/end state around
operator-controlled experiment blocks.

## Hypotheses and acceptance criteria

- Every configured collector runs independently and produces a JSON-serializable
  result containing its command, return code, stdout, stderr, timestamps,
  duration, timeout flag, and coarse execution status.
- A nonzero exit, timeout, or local process-launch failure in one collector does
  not suppress the remaining collectors.
- The command probe preserves a timestamped `results.json` under `artifacts/`.
- The controller preserves start and end JSON snapshots for every named block.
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

5. After reviewing the samples, capture start/end state around one or more
   operator-controlled blocks:

   ```powershell
   python controller.py run --block enable_dp12 --block recovery
   ```

`collection_commands.py` exposes the single public collection function used by
both `test_collection_commands.py` and `controller.py`. Each collector runs
through a separate SSH invocation so its stdout, stderr, exit status, and
timeout remain independent. After the operator completes each action, the
controller waits `controller.settle_seconds` before collecting the end state.

`prepare_ssh.py` is intentionally limited to appending the controller's public
key and installing the disposable live session's passwordless sudo rule. Live
connection and collector behavior are checked separately.

## Environment requirements

- Windows controller with Python and OpenSSH `ssh` on `PATH`.
- Key-based SSH authentication to the Ubuntu target.
- Ubuntu commands used by the collectors: Bash, coreutils, `find`, `base64`,
  `sha256sum`, `lspci`, and optionally `gdctl`.
- Noninteractive sudo for DRM debugfs collectors. Lack of permission is retained
  as a nonzero result rather than aborting the collection.
- The controller must be run in an interactive terminal.

## Expected outputs

```text
artifacts/
├── YYYY-MM-DD_HHMMSS_microseconds_offset_test_collection_commands/
│   └── results.json
└── YYYY-MM-DD_HHMMSS_microseconds_offset_block_snapshots/
    ├── enable_dp12/
    │   ├── start.json
    │   └── end.json
    └── recovery/
        ├── start.json
        └── end.json
```

The JSON embeds raw textual command output. EDID bytes are represented as
base64 alongside a separate metadata collector containing byte counts and
SHA-256 hashes. If later samples show that any source is too large for bounded
JSON capture, a successor experiment should move that source into an adjacent
artifact file and retain only its path, size, and hash in the manifest.

