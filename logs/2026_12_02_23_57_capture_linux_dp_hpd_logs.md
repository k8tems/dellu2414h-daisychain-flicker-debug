# TODO: capture Linux DisplayPort HPD and MST logs

Use two USB drives so the Linux live environment remains separate from the
captured evidence:

- USB 1: a recent Linux live image, booted directly on the computer without
  installing it.
- USB 2: a writable FAT32 or exFAT drive used only to retain the logs.

WSL is not suitable for this test because Windows retains control of the
physical GPU, DisplayPort connectors, HPD interrupts, and MST topology.

## Preparation

- Connect the monitors in the normal daisy-chain topology and reproduce the
  flicker once before logging to confirm that it also occurs under Linux.
- Insert the logging USB and run `lsblk -f` to identify its mount point. Do not
  guess the device name or format either USB during this procedure.
- In the commands below, replace `/media/ubuntu/LOGS` with the logging USB's
  actual mounted path.
- Note the live distribution and version, kernel version (`uname -a`), GPU
  model (`lspci -nnk | grep -A3 -E 'VGA|3D|Display'`), and GPU driver.

## Capture

Enable verbose DRM logging:

```sh
sudo sh -c 'echo 0x1ff > /sys/module/drm/parameters/debug'
```

In the first terminal, save the live kernel stream:

```sh
sudo journalctl -kf -o short-monotonic \
  | sudo tee /media/ubuntu/LOGS/hpd-test.log
```

In a second terminal, save DRM kernel notifications:

```sh
sudo udevadm monitor --kernel --property --subsystem-match=drm \
  | sudo tee /media/ubuntu/LOGS/drm-udev.log
```

Reproduce the flicker and record the approximate time and what each monitor
did. Let both commands continue for several seconds afterward, then stop them
with `Ctrl+C`.

Save the full kernel log for the current boot as additional context:

```sh
sudo journalctl -k -b -o short-monotonic \
  | sudo tee /media/ubuntu/LOGS/full-kernel-log.txt
```

Save the environment details:

```sh
{
  date --iso-8601=seconds
  uname -a
  lspci -nnk | grep -A3 -E 'VGA|3D|Display'
} | sudo tee /media/ubuntu/LOGS/environment.txt
```

Flush pending writes before removing the logging USB:

```sh
sync
sudo umount /media/ubuntu/LOGS
```

## Interpretation limits

Search the logs for `HPD`, `hotplug`, `MST`, `sideband`, `topology`, `DPCD`,
`AUX`, `link status`, and `link training`.

The GPU sees the main monitor's upstream HPD signal. It does not directly see
DP-out pin 18 between the main and sub monitors. The STDP4320 must propagate a
downstream event upstream as an HPD IRQ or MST message for Linux to record it.
Therefore:

- a matching HPD/MST log at the time of flicker is useful positive evidence;
- an empty log does not prove that no downstream HPD pulse or link disturbance
  occurred; and
- electrical capture of DP-out pin 18 remains necessary to directly observe
  the downstream HPD signal.
