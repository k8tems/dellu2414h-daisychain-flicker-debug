# Plan: test on Ubuntu laptop without daisy chain

## Experiment identity

- Group: `ubuntu_mst_daisychain_logging`
- Name: `test_on_ubuntu_laptop_no_daisychain`

## Objective

Validate the remote-control and capture workflow on an Ubuntu laptop before
using it on the RTX 3060 desktop and real DisplayPort MST daisy chain.

This experiment tests two distinct layers:

1. network-only SSH/SCP login, upload, and download behavior; and
2. an end-to-end timed logging run followed by remote packaging, checksum-
   verified download, local extraction, and manual artifact review.

It does not attempt to reproduce or characterize the U2414H flicker.

## Hypotheses and acceptance criteria

### Network-only partial tests

- SSH can execute a unique marker command on the configured host.
- SCP upload preserves a generated file's SHA-256 on the remote host.
- SCP download preserves a remotely generated file's SHA-256 locally.

These tests must remain unaware of capture scripts, DRM, HPD, README files,
experiment artifacts, or other application-level behavior.

### End-to-end test

- Target scripts deploy to the configured Ubuntu experiment directory.
- A timed capture completes without a daisy chain.
- The remote run directory is packaged beside, not inside, its tarball.
- The tarball and checksum download into local `artifacts/`.
- The local SHA-256 matches the remote-generated sidecar.
- Files extract directly into the matching timestamped run directory.
- The tarball and checksum remain after extraction.
- The user manually reviews the extracted artifacts; the controller does not
  interpret whether the logs contain meaningful display events.

## Canonical inputs

- Machine-local connection configuration derived from
  `../config/connection.example.ini`.
- OpenSSH host alias and credentials managed outside the repository through
  the controller user's `~/.ssh/config` and key storage.
- Ubuntu laptop used only to test workflow mechanics; no MST daisy chain is
  connected or required.

## Source experiment

None.

## Copied helpers

No helper packages were copied.

Review copied helper code and configuration schemas before use. Machine-local
INI files are intentionally not copied; create them from the adjacent example
files and keep them ignored.

## Scripts and execution order

### Configuration

Copy the experiment-local example without committing the populated file:

```powershell
Copy-Item config\connection.example.ini config\connection.ini
```

Edit `connection.ini` with the OpenSSH host alias and absolute remote group
path. It contains application configuration, not passwords or private keys.

### Network-only partial tests

Run individually:

```powershell
python controller.py test-login
python controller.py test-upload
python controller.py test-download
```

Or run all three in sequence:

```powershell
python controller.py test-transport
```

### Deployment only

```powershell
python controller.py deploy
```

### End-to-end test

```powershell
python controller.py run-end-to-end
```

The controller deploys `target/capture.sh`, executes the timed run, downloads
the tarball and SHA-256 sidecar, verifies the archive, and extracts it. The
user then manually opens and reviews the timestamped artifact directory.

### Create a successor experiment

Create a fresh timestamped experiment in this group while copying the current
controller, target scripts, local ignore rules, configuration, and successor
generator:

```powershell
python create_successor.py new_experiment_name
```

The repository initializer creates fresh `docs/` and `artifacts/` directories;
their contents are not copied from this experiment. Review the copied populated
`config/connection.ini` and the new plan before running the successor.

## Environment requirements

Controller machine:

- Windows with `python`, `ssh`, and `scp` available on `PATH`.
- A working Host entry in `~/.ssh/config` using key-based authentication.
- Populated ignored `../config/connection.ini`.

Ubuntu target laptop:

- Directly booted Ubuntu with persistent storage.
- SSH server reachable through the configured alias.
- Bash, `journalctl`, `udevadm`, `lspci`, `lsmod`, `sha256sum`, and `tar`.
- Noninteractive `sudo` access for the automated DRM-debug and kernel-journal
  capture. The preflight fails rather than waiting for a password prompt.
- `/sys/module/drm/parameters/debug` present and readable through
  noninteractive `sudo`; ordinary-user read permission is not required.
- No DisplayPort MST daisy chain is required.

## Expected outputs

Remote and local experiment layouts match after a successful end-to-end run:

```text
artifacts/
├── YYYY-MM-DD_HHMMSS_description.tar.gz
├── YYYY-MM-DD_HHMMSS_description.tar.gz.sha256
└── YYYY-MM-DD_HHMMSS_description/
    ├── README.md
    ├── environment.txt
    ├── kernel-live.log
    ├── drm-udev.log
    └── kernel-boot.log
```

The tarball is generated from the contents of the timestamped directory, so
extraction places those files directly under the local directory without an
extra wrapper or `logs/` level. Neither the remote nor local tarball is deleted
automatically.

