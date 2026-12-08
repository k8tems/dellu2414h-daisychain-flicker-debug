# PM25LD020 binary analysis results

## Input and execution

The user verified that two reads had matching SHA-256 hashes. This run
independently verified the configured image against its recorded SHA-256 and
size of 262,144 bytes. Python 3.12.14 ran the survey and targeted checks.
Binwalk 3.1.0 reported zero matches in both its default scan and its
all-offset scan. [Input record](../../../../docs/AI/dell_u2414h/hardware.md#u7) ·
[Default scan](../artifacts/binwalk_default.txt) ·
[All-offset scan](../artifacts/binwalk_all_offsets.txt)

To reproduce from this experiment directory in PowerShell, copy the example
configuration if a local configuration is needed, then run both stages.

~~~powershell
Copy-Item helpers/project/config/paths.example.ini helpers/project/config/paths.ini
& ..\..\..\.venv\Scripts\python.exe binary_survey.py --check
& ..\..\..\.venv\Scripts\python.exe binary_survey.py
& ..\..\..\.venv\Scripts\python.exe check_candidates.py
~~~

## Region map

Offsets are relative to the flash dump and interval ends are exclusive.
The survey recorded per-KiB entropy, fill runs of at least 64 bytes, and
candidate magic and string offsets. No nonuniform aligned 1 KiB blocks were
repeated. [Survey data](../artifacts/survey.json)

| Flash interval | Observations |
| --- | --- |
| 0x00000–0x2F186 | Main mixed code and data region. Startup is at 0x00000. The string DellU2414H delay 1500ms starts at 0x00562. |
| 0x2F186–0x2F200 | 122 bytes of FF. |
| 0x2F200–0x30140 | Sparse data with long zero runs, Dp4320 at 0x2F257, and a checksum-valid EDID 1.3 base block at 0x2F25D named DELL 1704FPT. Its manufacturer code is BNQ. |
| 0x30140–0x30300 | 192 bytes of FF, then 256 zero bytes. |
| 0x30300–0x30BCC | Mixed data. Pegasus Splitter App 0.41 starts at 0x30310 and the TestRel 8 variant at 0x30330. A second EDID 1.3 base block at 0x30360 names M220MV with manufacturer VIZ. Its tag-02 extension at 0x303E0 and the base block both pass their checksums. |
| 0x30BCC–0x3FF00 | 62,260 bytes of FF. |
| 0x3FF00–0x40000 | Zero fill through 0x3FFC0, then a short x86 stub and a trailer containing PEGG at 0x3FFF0. |

The two EDIDs are embedded records. Their runtime use remains open. The
tail marker and nearby fields are a candidate firmware trailer, with field
meanings and format-level checksum still open. The hand-selected magic
search found the EDID headers and no ELF, ZIP, gzip, XZ, uImage, or flattened
device-tree signatures. [Targeted checks](../artifacts/candidate_checks.json)

## Instruction set and entry points

1. **Application startup at flash offset 0x00000.** The
   16-bit x86 decode initializes SS, DS, and ES to zero, sets SP to 0x8000,
   then loads DS with 0x42F2 and uses REP MOVSW to copy 0x0F40 bytes from
   42F2:0000 into 0000:0D00. A later REP STOSW clears memory. The combined
   segment setup, stack initialization, and memory initialization make this
   a stronger entry candidate than any standalone opcode match.
2. **Candidate boot handoff at flash offset 0x3FFC0.** The stub sets DS to zero,
   stores 0x0400 at 0000:C9C0, and jumps at flash offset 0x3FFCF to
   4000:0000. If the main program is visible at linear address 0x40000,
   this targets its startup at flash offset zero. The register write's
   purpose and the path that reaches the tail stub are open.
3. **Later transfer at flash offset 0x00047.** Its far jump encodes target
   4003:027A (linear address 0x402AA under standard real-mode arithmetic).
   A flat 0x40000 load base would land at flash offset 0x002AA, on the final
   immediate byte of the apparent instruction F7 C7 01 00. That mismatch
   leaves the later handoff unresolved and limits the flat mapping to a
   hypothesis for the first transfer.

At flash offset 0x3FFF0 the bytes begin with the PEGG marker. A hardware
reset vector has not been established. The STDP4320 datasheet documents
internal-ROM startup and an external-ROM bootstrap option. Dell's boot
strapping and the runtime address mapping of the flash tail are open.
[Targeted checks](../artifacts/candidate_checks.json) ·
[STDP4320 boot documentation](https://www.mouser.com/datasheet/2/936/STDP4320_03c-3105399.pdf#page=31) ·
[Bootstrap table](https://www.mouser.com/datasheet/2/936/STDP4320_03c-3105399.pdf#page=44)

## Subsystem attribution

The Dell-specific string, Dp4320, Pegasus application strings, and 16-bit
x86 startup strongly support an STDP4320-family DisplayPort splitter image
for the U2414H. Kinetic's STDP4320 block diagram labels the core Turbo186,
and a TI reference schematic labels the splitter Pegasus. The board's exact
BGA part number and its electrical connection to U7 remain unverified.
[Kinetic block diagram](https://www.mouser.com/datasheet/2/936/STDP4320_03c-3105399.pdf#page=13) ·
[TI schematic](https://www.ti.com/lit/df/tidrn40/tidrn40.pdf#page=13)
