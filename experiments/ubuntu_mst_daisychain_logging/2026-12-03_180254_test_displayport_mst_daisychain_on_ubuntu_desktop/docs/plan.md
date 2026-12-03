# Plan: test DisplayPort MST daisy chain on Ubuntu desktop

## Experiment identity

- Group: `ubuntu_mst_daisychain_logging`
- Name: `test_displayport_mst_daisychain_on_ubuntu_desktop`

## Objective

Capture the DisplayPort and DRM activity produced when DP 1.2 is enabled on the
first Dell U2414H and then attempt the reported Netflix thumbnail-hover flicker
trigger on the resulting MST daisy chain.

## Hypotheses and acceptance criteria

- Enabling DP 1.2 produces observable connector, topology, hotplug, link, or
  modeset activity in the `enable_dp12` phase.
- The resulting connector snapshots preserve evidence of the active MST
  topology and attached displays.
- The `thumbnail_hover` phase cleanly isolates logs produced while attempting
  the known trigger.
- The operator's yes/no flicker observation is preserved with the trigger logs.
- Packaging, transfer, checksum verification, and extraction complete without
  interpreting flicker solely from the logs.

Failure to reproduce flickering is a valid observation and must not be treated
as proof that the monitor or topology cannot flicker under other conditions.

## Canonical inputs

- Ubuntu desktop with the RTX 3060 driving the monitor topology.
- DisplayPort connection from the RTX 3060 to the first Dell U2414H.
- DisplayPort daisy-chain connection from the first U2414H output to the second
  U2414H input.
- Experiment-local `config/connection.ini`, ignored by Git.
- Netflix thumbnail page opened manually in the Ubuntu browser.

## Source experiment

`ubuntu_mst_daisychain_logging/2026-12-03_165504_test_hdmi_hotplug_on_ubuntu_laptop`

## Copied implementation

The source experiment's `common.py`, `controller.py`, `transport_tests.py`,
`create_successor.py`, `target/`, `.gitignore`, and `config/` were copied.
The controller prompts, remote phase protocol, metadata, and topology collection
were tailored for this experiment.

## Scripts and execution order

### Readiness state

Before the controller initializes logging, the operator confirms:

- the physical DisplayPort daisy chain is connected;
- DP 1.2 is disabled on the first U2414H;
- Netflix is open in the Ubuntu browser with thumbnails loaded;
- hover previews work; and
- the flicker trigger has not yet been attempted.

This is a manual confirmation. A prior Windows check can establish that the
account and page work on Windows, but it does not establish that the Ubuntu
browser is ready.

### Optional transport checks

```powershell
python transport_tests.py all
```

### Interactive experiment

```powershell
python controller.py run-end-to-end
```

The local controller performs two blocks:

1. `enable_dp12`
   - remotely starts fresh kernel and DRM-udev logging;
   - prompts the operator to enable DP 1.2 on the first U2414H;
   - waits for the operator to confirm that the topology has settled;
   - captures the configured settling interval; and
   - remotely stops the phase.
2. `thumbnail_hover`
   - remotely starts fresh logging;
   - prompts the operator to hover over several Netflix thumbnails repeatedly;
   - waits for confirmation that the attempt is complete;
   - captures the configured settling interval;
   - remotely stops the phase; and
   - asks whether flickering was observed.

The remote target records capture start, operator confirmation, and capture stop
timestamps. It also records connector status, enabled state, modes, and EDID
SHA-256 values before and after each block.

The experiment requires a local interactive terminal and must not be launched
unattended.

## Environment requirements

Controller machine:

- Windows with Python, `ssh`, and `scp` on `PATH`.
- Working key-based authentication to the Ubuntu desktop.
- Populated ignored `config/connection.ini`.

Ubuntu desktop:

- SSH server with SFTP enabled.
- Noninteractive `sudo`.
- Bash, `journalctl`, `udevadm`, `lspci`, `lsmod`, `sha256sum`, and
  `tar`.
- Read/write access to `/sys/module/drm/parameters/debug` through sudo.
- Normal graphical boot, not Safe Graphics.
- Browser and Netflix thumbnails ready before capture.

The run records the active Nvidia or Nouveau driver rather than assuming which
driver owns the RTX 3060.

## Expected outputs

```text
artifacts/
├── YYYY-MM-DD_HHMMSS_displayport_mst_dp12_netflix_hover.tar.gz
├── YYYY-MM-DD_HHMMSS_displayport_mst_dp12_netflix_hover.tar.gz.sha256
└── YYYY-MM-DD_HHMMSS_displayport_mst_dp12_netflix_hover/
    ├── README.md
    ├── readiness.txt
    ├── environment.txt
    ├── enable_dp12/
    │   ├── kernel-live.log
    │   ├── drm-udev.log
    │   ├── timing.txt
    │   ├── connectors-start.txt
    │   └── connectors-stop.txt
    ├── thumbnail_hover/
    │   ├── kernel-live.log
    │   ├── drm-udev.log
    │   ├── timing.txt
    │   ├── connectors-start.txt
    │   ├── connectors-stop.txt
    │   └── observation.txt
    └── kernel-boot.log
```

The tarball and checksum are retained locally but ignored by the experiment's
`.gitignore`. Extracted logs remain available for review and version control.
