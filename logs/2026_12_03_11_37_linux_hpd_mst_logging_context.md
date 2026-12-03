# Context: planned Linux HPD/MST logging

This note preserves the working context needed to continue the Linux logging
task from another Codex computer or chat. It is an informal handoff note, not
canonical evidence or a completed experiment result.

## Investigation objective

Determine whether the Dell U2414H flicker observed with DisplayPort 1.2 MST
daisy-chaining coincides with HPD, MST topology, AUX/DPCD, or link-training
activity visible to a Linux GPU driver. The ultimate project objective remains
a practical fix for the monitor flicker; Linux logging is one diagnostic step.

## User-provided board observations

The user reported tracing DisplayPort-out connector pin 18 through nearby
components toward the large ST-marked BGA and around U7. The physical mapping
is tentative and includes uncertain component identifications.

The large BGA visibly carries an ST logo and an etched marking beginning with
`STDP4`; paint obscures part of the marking. The user also observed a large
painted `G`, treated as a likely factory inspection or process mark rather
than part identification.

These are direct user observations. The following remain working hypotheses:

- the BGA is probably an STDP4320-family DisplayPort 1.2 MST splitter;
- U7, previously identified as a Pm25LD020 SPI flash, may provide external
  configuration or firmware for that device; and
- the tentative pin-18 route may be part of the downstream HPD input path.

## HPD model used for the test

- DisplayPort pin 18 is HPD.
- A steady asserted level indicates downstream presence/readiness.
- A sufficiently long deassertion can represent disconnect.
- A short HPD IRQ pulse can request that the upstream device read status over
  AUX; it is not limited to physical cable insertion.
- In a daisy chain, the sub monitor supplies downstream HPD to the main
  monitor's MST branch device. The branch device separately communicates
  upstream status or IRQ information to the GPU.

The high-speed DP-out video path is expected to be handled by dedicated MST
hardware rather than by monitor firmware copying the main panel framebuffer.
Firmware may still configure or recover the branch device, link, HPD, clocks,
power states, or payload allocation.

## Why Linux is being used

Empty Windows Event Logs or ETW output do not rule out HPD or link retraining.
Low-level events may be handled inside the GPU, driver, MST branch device, or
downstream monitor without a persistent Windows event.

WSL cannot perform this capture because Windows retains ownership of the
physical GPU, DP connectors, HPD interrupts, and MST topology. Linux must boot
directly on the test computer.

Linux DRM can report some HPD, MST topology, sideband, AUX/DPCD, connector, and
link events. However, Linux observes only what reaches the GPU through the
main monitor's upstream interface. It cannot directly observe DP-out pin 18
between the two monitors. An empty Linux log therefore remains compatible
with a downstream-only disturbance.

## Selected environment

- GPU: Nvidia GeForce RTX 3060 (Ampere).
- Linux: Ubuntu 26.04.1 LTS Desktop, x86-64.
- Media: one 32-GB-or-larger USB with approximately 12--16 GB persistence.
- Driver baseline: Ubuntu's recommended Nvidia driver using Nvidia's open GPU
  kernel modules, verified after reboot.
- Remote operation: a laptop on the same LAN may run Codex and connect to the
  Ubuntu test computer over SSH/SCP.

Nouveau is not equivalent to the intended Nvidia-driver baseline. It may be
tested later as a separate comparison.

## Setup decisions

- Create the USB with Rufus on the laptop.
- Rufus will erase the selected USB, which currently contains bootable Windows
  media; other removable drives should be disconnected before writing it.
- Configure persistence in Rufus before starting the write.
- Boot **Try Ubuntu**, not **Install Ubuntu**.
- Verify both home-file persistence and system-level persistence across
  reboot before relying on the USB.
- Install and enable `openssh-server` once persistence is confirmed.
- Use a temporary SSH key where practical; do not expose port 22 through the
  router.
- Install the recommended Nvidia driver only after booting the USB on the RTX
  3060 desktop.

## Repository organization

- Experiment group: `ubuntu_mst_daisychain_logging`.
- First active experiment:
  `test_on_ubuntu_laptop_no_daisychain`. It validates only SSH/SCP transport
  and the complete remote logging workflow on an Ubuntu laptop. It is not a
  daisy-chain or flicker experiment.
- The earlier `baseline_nvidia_open_driver_hpd_capture` draft was superseded
  before execution and is scheduled for manual deletion by the user.
- Choose later experiment names from their actual context, such as a changed
  driver, topology, cable, reproduction action, or hardware modification.
- Each capture run uses `artifacts/YYYY-MM-DD_HHMMSS_short_description/` and
  contains its own `README.md` plus raw logs. A same-named `.tar.gz` and
  `.tar.gz.sha256` sit beside the run directory under `artifacts/`.
- The run description must use lowercase letters, numbers, and underscores.
- After retrieval and review, preserve complete capture directories under
  `datasets/mst/`; do not silently rewrite raw logs.
- SSH login, upload, and download partial tests are network-only. They verify
  unique markers and SHA-256 preservation without knowing about the capture
  application.
- The no-daisy-chain end-to-end test runs the actual capture, packages it on
  the Ubuntu target, downloads and verifies the tarball, extracts directly
  into the same-named local artifacts directory, and stops for manual review.

## Interpretation discipline

- A time-correlated HPD, MST, AUX/DPCD, topology, or link-training message is
  useful positive evidence.
- No relevant kernel event is also meaningful, but does not prove electrical
  inactivity on downstream HPD.
- Reproduction under Linux and absence under Linux must not automatically be
  attributed to hardware or Windows respectively; the driver, kernel,
  compositor, timing, and link configuration also change.
- Direct electrical capture of DP-out pin 18 remains the strongest way to
  observe downstream HPD behavior.
