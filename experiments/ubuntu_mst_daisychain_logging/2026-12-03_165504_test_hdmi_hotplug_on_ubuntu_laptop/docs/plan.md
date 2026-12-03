# Plan: test HDMI hotplug on Ubuntu laptop

## Experiment identity

- Group: `ubuntu_mst_daisychain_logging`
- Name: `test_hdmi_hotplug_on_ubuntu_laptop`

## Objective

Verify that the Ubuntu logging workflow captures a deliberate external-display
hotplug event by disconnecting and reconnecting a Dell U2414H over HDMI.

This is a workflow and DRM/KMS logging test. It does not test DisplayPort, MST
topology discovery, an MST branch device, or the reported U2414H flicker.

## Hypotheses and acceptance criteria

- The complete remote capture, packaging, checksum verification, download, and
  extraction workflow succeeds.
- The disconnect and reconnect phases each produce their own kernel, DRM udev,
  and timing files.
- Each phase records remote capture start and stop times so its logs have
  explicit action boundaries.
- Results are described only as HDMI/DRM hotplug evidence and are not treated as
  evidence about DisplayPort MST behavior.

## Canonical inputs

- Dell U2414H connected directly to the Ubuntu laptop through HDMI.
- Experiment-local `config/connection.ini`, derived from
  `config/connection.example.ini` and ignored by Git.
- OpenSSH credentials managed outside the repository.

## Source experiment

`ubuntu_mst_daisychain_logging/2026-12-03_121547_test_on_ubuntu_laptop_no_daisychain`

## Copied implementation

The source experiment's controller, target scripts, ignore rules, and
configuration were copied, then tailored for this HDMI hotplug test. Shared
controller and transport functionality is in `common.py`; network-only checks
are in `transport_tests.py`. This experiment's versioned successor generator is
`create_successor.py`. The populated `config/connection.ini` remains
machine-local and ignored.

## Scripts and execution order

Before starting, connect the U2414H over HDMI and confirm that Ubuntu detects
and uses it. No Displays UI interaction is required during capture.

Run the target preflight after deployment. Then, from an interactive PowerShell
terminal, start the end-to-end controller from this experiment directory:

```powershell
python controller.py run-end-to-end
```

The independent SSH/SCP checks are kept outside the controller:

```powershell
python transport_tests.py login
python transport_tests.py upload
python transport_tests.py download
python transport_tests.py all
```

Create a fresh timestamped successor from this experiment with:

```powershell
python create_successor.py new_experiment_name
```

The repository initializer creates fresh `docs/` and `artifacts/` directories.
The implementation, experiment-local configuration, ignore rules, and this
version of the successor generator are copied.

The local controller opens one remote capture session, enables DRM debugging
once, and then controls two separate phases:

1. The controller remotely starts fresh disconnect-phase listeners.
2. The local controller prompts for HDMI removal.
3. Disconnect HDMI and press Enter after completing the action.
4. The controller captures three additional seconds, then remotely stops those
   listeners.
5. The controller remotely starts fresh reconnect-phase listeners and locally
   prompts for HDMI insertion.
6. Reconnect HDMI and press Enter after completing the action.
7. The controller captures three additional seconds, remotely stops the
   listeners, restores the original DRM debug value, packages the run, and
   returns control.

The controller refuses to run without an interactive terminal. This experiment
must be run by the operator and must not be launched unattended.

## Environment requirements

Controller machine:

- Windows with `python`, `ssh`, and `scp` available on `PATH`.
- Working key-based SSH authentication to the Ubuntu target.
- Populated ignored `config/connection.ini`.

Ubuntu target laptop:

- Running SSH server with the SFTP subsystem enabled.
- Noninteractive `sudo` for the capture commands.
- Bash, `journalctl`, `udevadm`, `lspci`, `lsmod`, `sha256sum`, and `tar`.
- `/sys/module/drm/parameters/debug` readable and writable through
  noninteractive `sudo`.
- Dell U2414H connected directly over HDMI before capture begins.

## Expected outputs

```text
artifacts/
├── YYYY-MM-DD_HHMMSS_hdmi_disconnect_reconnect.tar.gz
├── YYYY-MM-DD_HHMMSS_hdmi_disconnect_reconnect.tar.gz.sha256
└── YYYY-MM-DD_HHMMSS_hdmi_disconnect_reconnect/
    ├── README.md
    ├── environment.txt
    ├── disconnect/
    │   ├── kernel-live.log
    │   ├── drm-udev.log
    │   └── timing.txt
    ├── reconnect/
    │   ├── kernel-live.log
    │   ├── drm-udev.log
    │   └── timing.txt
    └── kernel-boot.log
```

The archive and checksum remain local but are ignored by the experiment-local
`.gitignore`. The extracted files remain available for manual review and
version control.
