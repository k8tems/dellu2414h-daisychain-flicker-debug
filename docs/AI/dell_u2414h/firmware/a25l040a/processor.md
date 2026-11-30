# Dell U2414H A25L040A firmware execution platform

This document describes the processor assumptions needed to analyze the Dell
U2414H firmware image stored in the A25L040A serial flash. The directory name
identifies the source storage device and dump provenance; it does not identify
the processor that executes the image.

Reference image:
`bin/dell_u2414h/firmware/a25l040a/A25L040A0-F.bin` (512 KiB),
SHA-256
`ab82e2c2141e88909d7596f48b28c089bbede84b6416301f8397e9f41ca89085`.

## Storage and execution model

The A25L040A is a 4-Mbit (512-KiB) SPI-compatible NOR flash memory made by
AMIC Technology. It stores bytes and implements read, program, erase, status,
identification, and protection commands. It is not a CPU and cannot execute
the firmware it contains.

A separate, currently unidentified system-on-chip reads the stored image and
executes its code. The available evidence does not yet establish whether the
SoC copies code into internal memory, fetches it through a mapped external-code
interface, or uses an internal cache or another implementation. Consequently,
"the A25L040A firmware" means firmware acquired from that flash device, not
firmware executed by an A25L040A processor.

The AMIC
[A25L040A datasheet](https://docs.rs-online.com/4c56/0900766b812f9be9.pdf)
documents the storage device's electrical interface and commands. It cannot
name the firmware's reset or interrupt sources, SFRs, XDATA registers,
peripherals, or bank-selection mechanism; those belong to the executing SoC.

## Processor identification status

The exact SoC and complete part number have not been confirmed from a readable
board marking, schematic, or device-specific technical manual. Do not assign a
specific MStar, MediaTek, or other scaler part number solely from generic
monitor architecture, third-party reports, or instruction-set similarity.

Current evidence supports only the following conclusions:

| Claim | Status | Basis |
| --- | --- | --- |
| The A25L040A is storage, not the executing processor | Confirmed | AMIC datasheet and device function |
| Another device executes or consumes the stored firmware | Confirmed | The flash has no processing core |
| The firmware instruction set is 8051-compatible | Strong binary-derived evidence | Reset vector, direct addressing, SFR operations, `MOVC`/`MOVX`, calls, jumps, and `RETI` decode coherently as 8051 instructions |
| The executing device uses an exact standard 8051 implementation | Unresolved | Compatible instruction decoding does not identify derivative-specific extensions or memory mapping |
| The executing SoC belongs to the MStar MST9U family | Unconfirmed candidate | No exact board-level part identification has been recorded in this repository |
| This firmware or its SoC owns DisplayPort, HDMI, or MST processing | Unresolved | No relevant handler, register block, or physical connection has been conclusively identified |

The conservative Ghidra processor selection is therefore
`8051:BE:16:default`. It is an analysis model supported by the code bytes, not
an identification of the complete SoC.

## Architectural interpretation

The image follows the early conventional 8051 vector layout:

| Code address | Conventional 8051 role | Observed target |
| ---: | --- | ---: |
| `0x0000` | Reset | `0x305C` |
| `0x0003` | External interrupt 0 | `0x34E2` |
| `0x000B` | Timer 0 | `0x27FE` |
| `0x0013` | External interrupt 1 | `0x29D8` |

These conventional names identify CPU-level vector positions, not the
external hardware connected to them. In particular, "external interrupt 0"
and "external interrupt 1" do not establish a DisplayPort, HDMI, panel, or
other peripheral source.

Bytes from code address `0x0016` form a lookup table read by `MOVC`, including
bytes at later conventional 8051 vector positions. Those positions must not be
labeled as active interrupt vectors merely because a generic 8051 manual
assigns names to those addresses. The confirmed handlers and limitations are
documented in [`interrupts.md`](interrupts.md).

The firmware also uses the distinct 8051 memory spaces expected by the
analysis model:

- `CODE` contains instructions and constants read with `MOVC`;
- internal data memory contains the stack and directly addressed state;
- SFR addresses control CPU or derivative-specific facilities;
- `XDATA` is accessed with `MOVX` and contains both state and apparent
  hardware registers.

Standard 8051 documentation can explain the instruction encodings, core SFRs,
and conventional early vectors. It cannot explain proprietary SFRs, the XDATA
peripheral map, or the observed code-bank selector. Those require the exact
SoC documentation, board evidence, or behavioral validation.

## Banked code implication

An ordinary 8051 code address is 16 bits, while the reference image is
512 KiB. Static analysis found an apparent hardware bank selector at XDATA
`0x1019` and a software-visible current-bank value in internal RAM `0x17`.
This is consistent with an SoC-specific extension exposing portions of the
external firmware through a 16-bit logical code space.

The detailed evidence and the distinction between confirmed byte layout and
the inferred switched-window model are maintained in [`bank.md`](bank.md).
The generic 8051 architecture does not define XDATA `0x1019`; its meaning is
derived from repeated firmware behavior and remains subject to hardware or
runtime confirmation.

## Investigation boundary

Identifying the exact SoC would improve register naming and peripheral
attribution, but it is not a prerequisite for following firmware control flow.
Until stronger evidence is available:

- use generic 8051 names only where the instruction set or conventional core
  architecture supports them;
- describe unknown SFR and XDATA locations by address and observed behavior;
- keep peripheral ownership, especially DisplayPort and MST ownership,
  unresolved;
- separate third-party device-family reports from confirmed board evidence;
- do not use the A25L040A datasheet as a processor or peripheral reference.

## Open questions

- What is the exact part number of the SoC that executes this image?
- How does that SoC fetch or load code from the A25L040A?
- Which 8051-derivative extensions and proprietary SFRs does it implement?
- What physical hardware sources drive the two confirmed external-interrupt
  handlers?
- Which, if any, display-interface functions belong to this firmware?
