# Dell U2414H firmware

This overview records the current understanding of the Dell U2414H firmware
image acquired from the monitor's A25L040A flash device, including execution,
the main loop, interrupts, and the still-unresolved interface between the
firmware and its hardware. Bank organization is maintained separately in
[`bank.md`](bank.md).

The A25L040A is the SPI flash memory from which this image was acquired; it is
not the processor that executes the firmware. Processor assumptions, evidence,
and identification limits are documented in [`processor.md`](processor.md).
The board-level flash inventory and the distinction between U23 and U7 are
documented in [`../../hardware.md`](../../hardware.md).

This document does not describe the USB protocol between the XTW100 desktop
client and programmer. That belongs under `docs/AI/xtw100/desktop_client/`.

## Migration provenance

This document was migrated from
`xtw100_mojibake/docs/firmware/firmware.md`. Technical claims were retained;
repository paths and scope language were adapted for this project. References
to experiments that have not been migrated are explicitly identified as
legacy references.

## Reference image

- File: `bin/dell_u2414h/firmware/a25l040a/A25L040A0-F.bin`
- SHA-256: `ab82e2c2141e88909d7596f48b28c089bbede84b6416301f8397e9f41ca89085`
- Size: 512 KiB
- Apparent instruction set: 8051-compatible

The detailed static-analysis output remains in the legacy repository at
`xtw100_mojibake/artifact/20261125_163819_analyze_bank_mapping.py/`. Its
generating legacy experiment is
`xtw100_mojibake/20261125_163819_analyze_bank_mapping.py`.

## Bank organization

Physical layout, bank switching, the candidate logical memory map, and the
bank-aware Ghidra model are documented separately in [`bank.md`](bank.md).
The recovered main loop and interrupt handlers are documented in
[`main_loop.md`](main_loop.md) and [`interrupts.md`](interrupts.md).

## Execution and vectors

The exact executing SoC remains unidentified. The 8051-compatible processor
model used below is derived from the firmware bytes and does not establish
ownership of DisplayPort, HDMI, MST, or another monitor subsystem. See
[`processor.md`](processor.md).

Every programmed bank begins with the same reset vector:

```text
0000: 02 30 5c    LJMP 0x305C
```

Conservative vector-led 8051 decoding reaches 1,752 instructions (3,160
bytes), 85 calls, and 263 branches. Its highest reached address is `0x3952`;
it reaches no instruction at or above `0x4100`. These figures are identical
for banks 0 through 6 because all reached code lies in their common prefix.

The reset and interrupt vectors are therefore expected to belong to the
common low-address firmware region. Interrupt vectors are useful roots for
finding hardware-facing routines, but they are not the whole external
interface: the firmware may also access peripherals through polling,
memory-mapped XDATA, and proprietary SFRs.

## Main loop

The recovered startup path and bank-1 event loop are documented separately in
[`main_loop.md`](main_loop.md).

## Interrupt handlers

The confirmed vector stubs and analyses of external interrupts 0 and 1 and
timer 0 are documented separately in [`interrupts.md`](interrupts.md).

## Candidate hardware-control accesses

Static analysis identified writes worth investigating in real disassembly:

- Proprietary/unknown SFR `0x8E` is written with constant `1` at `0x305C`,
  immediately at reset entry.
- XDATA `0x175A` and `0x175B` receive small constants from several sites and
  are possible mode or selector registers.
- XDATA `0x41A3` through `0x41A5` receive small constants from shared code;
  `0x41A4` has the strongest repeated pattern in this group.
- Timer 0 registers `TL0` (`0x8A`) and `TH0` (`0x8C`) are written by reached
  code.

These are candidates, not named peripherals or a proven bank selector. Their
semantics require confirmation from full disassembly, hardware documentation,
or behavior observed on a device.

Two direct code-memory table reads have been recovered:

- `MOVC` at `0x2939`, using DPTR base `0x328F`.
- `MOVC` at `0x30CD`, using DPTR base `0x0016`.

## Investigation priority

Map the firmware-to-hardware interface by tracing interrupt handlers, polling
loops, XDATA accesses, and SFR accesses. This should be time-boxed; a perfect
memory map is not required before following the display, link, and MST-related
paths relevant to the flickering investigation.

## Open questions

- What scaler or MCU implements the observed proprietary SFR/XDATA map?
- What exact hardware sources feed external interrupt handlers `0x34E2` and
  `0x29D8`?
- Do the `0x3E00` and `0x1700` register blocks implement a DisplayPort,
  control-channel, or another receiver peripheral?
- Which accesses implement display output, input handling, serial buses, and
  other external interfaces?

## Limitations

The current decoder is deliberately conservative and can miss computed jumps
or code reached through indirect state. Matching bytes do not prove hardware
mapping. Proprietary register meanings require documentation or behavioral
confirmation.
