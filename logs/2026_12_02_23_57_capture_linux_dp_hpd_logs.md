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

Create a directory in persistent storage:

```sh
mkdir -p ~/hpd-logs
```

Connect the monitors in the normal daisy-chain topology. Confirm that both
monitors work and that the flicker can be reproduced under Linux before
starting the formal capture.

Save the environment details:

```sh
{
  date --iso-8601=seconds
  uname -a
  lspci -nnk | grep -A3 -E 'VGA|3D|Display'
  nvidia-smi
  lsmod | grep -E 'nvidia|nouveau'
  modinfo nvidia | grep '^license'
} | sudo tee ~/hpd-logs/environment.txt
```

Enable verbose DRM logging:

```sh
sudo sh -c 'echo 0x1ff > /sys/module/drm/parameters/debug'
```

## Capture

In the first terminal, save the live kernel stream:

```sh
sudo journalctl -kf -o short-monotonic \
  | sudo tee ~/hpd-logs/hpd-test.log
```

In a second terminal, save DRM kernel notifications:

```sh
sudo udevadm monitor --kernel --property --subsystem-match=drm \
  | sudo tee ~/hpd-logs/drm-udev.log
```

Reproduce the flicker and record its approximate time and what each monitor
did. Let both commands continue for several seconds afterward, then stop them
with `Ctrl+C`.

Save the full kernel log for the current boot as additional context:

```sh
sudo journalctl -k -b -o short-monotonic \
  | sudo tee ~/hpd-logs/full-kernel-log.txt
```

Flush pending writes:

```sh
sync
```

Confirm that the four expected files exist and are nonempty:

```sh
ls -lh ~/hpd-logs
```

Reboot once more and confirm that `~/hpd-logs` and its contents survived
before relying on the USB as the only copy of the evidence.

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
