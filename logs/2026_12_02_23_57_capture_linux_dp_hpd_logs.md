# TODO: capture Linux DisplayPort HPD and MST logs

Use one USB drive with persistent storage to boot Linux and retain the
captured logs across reboots.

## Selected test environment

- Distribution: Ubuntu 26.04.1 LTS Desktop, x86-64
- GPU: Nvidia GeForce RTX 3060 (Ampere)
- Driver: Ubuntu's recommended Nvidia driver using the Nvidia open GPU kernel
  modules
- USB size: 32 GB preferred
- Persistent-storage allocation: approximately 12--16 GB

The RTX 3060 supports Nvidia's open GPU kernel modules. WSL is not suitable
for this test because Windows retains control of the physical GPU,
DisplayPort connectors, HPD interrupts, and MST topology.

## Create and verify the persistent live USB

Create the Ubuntu live USB with persistence explicitly enabled. Creating the
bootable drive erases its existing contents, so verify the selected USB before
writing the image.

Boot the USB and select **Try Ubuntu**, not **Install Ubuntu**. Before
installing the Nvidia driver, verify that persistence actually survives a
reboot:

```sh
echo persistence-test > ~/persistence-test.txt
sync
```

Reboot from the USB, select **Try Ubuntu** again, and check:

```sh
cat ~/persistence-test.txt
```

Continue only if it prints `persistence-test`.

## Install and verify the Nvidia driver

Connect to the internet, then install Ubuntu's recommended Nvidia driver:

```sh
sudo apt update
sudo ubuntu-drivers install --recommended
sudo reboot
```

Secure Boot may require MOK enrollment before the Nvidia module can load. If
the driver does not load, complete the enrollment prompt during reboot or
temporarily disable Secure Boot for this isolated test.

After rebooting into **Try Ubuntu**, record and verify the active driver:

```sh
nvidia-smi
lspci -nnk | grep -A3 -E 'VGA|3D|Display'
lsmod | grep -E 'nvidia|nouveau'
modinfo nvidia | grep '^license'
```

Expected results:

- `nvidia-smi` recognizes the RTX 3060;
- `Kernel driver in use` is `nvidia`;
- Nvidia modules are loaded and `nouveau` is not; and
- the module information identifies the dual MIT/GPL open-module flavor.

Do not treat a capture made with Nouveau as directly equivalent to the normal
Nvidia-driver configuration. Nouveau can be tested later as a separate driver
comparison if useful.

## Prepare the capture

Before creating the real daisy-chain experiment, validate remote transport and
the complete logging workflow using the Ubuntu laptop experiment:

```text
experiments/ubuntu_mst_daisychain_logging/
└── 2026-12-03_121547_test_on_ubuntu_laptop_no_daisychain/
```

That experiment first tests only SSH login, hash-verified upload, and hash-
verified download. Its end-to-end command then deploys and runs a short timed
capture without a daisy chain, packages the remote result, downloads and
verifies the tarball, extracts it locally, and stops for manual artifact
review. See its `docs/plan.md` for the commands and acceptance criteria.

After the network-only and end-to-end tests pass, create a new experiment whose
name describes the actual daisy-chain context. Copy the validated scripts into
that experiment so its historical behavior does not depend on later changes to
the laptop-validation experiment.

Connect the monitors in the normal daisy-chain topology and confirm that both
work and that the flicker can be reproduced under Linux before starting that
formal capture.

## Capture

Each execution produces the same remote and local artifact layout:

```text
artifacts/
├── YYYY-MM-DD_HHMMSS_short_description.tar.gz
├── YYYY-MM-DD_HHMMSS_short_description.tar.gz.sha256
└── YYYY-MM-DD_HHMMSS_short_description/
    ├── README.md
    ├── environment.txt
    ├── kernel-live.log
    ├── drm-udev.log
    └── kernel-boot.log
```

The raw remote files are stored directly inside the timestamped directory. The
same-named tarball and checksum sit beside it. After download, checksum
verification, and extraction, the local structure matches the remote one. The
tarballs are retained until the user manually deletes them.

Open the extracted run's `README.md`, fill in the operator-observation fields,
and manually inspect the artifacts. Do not overwrite or reuse an earlier run
directory. After review, preserve accepted canonical evidence under
`datasets/mst/` without silently changing the raw logs.

## Interpretation limits

Search the logs for `HPD`, `hotplug`, `MST`, `sideband`, `topology`, `DPCD`,
`AUX`, `link status`, `link training`, and `nvidia`.

The GPU sees the main monitor's upstream HPD signal. It does not directly see
DP-out pin 18 between the main and sub monitors. The STDP4320 must propagate a
downstream event upstream as an HPD IRQ or MST message for Linux to record it.
Nvidia's open kernel modules also do not guarantee that every internal HPD or
link-training operation will be logged. Therefore:

- a matching HPD/MST log at the time of flicker is useful positive evidence;
- an empty log does not prove that no downstream HPD pulse or link disturbance
  occurred; and
- electrical capture of DP-out pin 18 remains necessary to directly observe
  the downstream HPD signal.
