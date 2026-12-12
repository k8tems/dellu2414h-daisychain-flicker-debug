# Pegasus Splitter App 0.41 region map

The open Ghidra program `/Pegasus Splitter App 0.41` uses the Dell
`PM25LD020_C.bin` image at `0x400000`. Ghidra's executable SHA-256 matches
the local file. The flash version strings identify `Pegasus Splitter App 0.41`
and `Pegasus Splitter App 0.41.TestRel 8` at `0x430310` and `0x430330`.
All ranges below include the start and exclude the end.
[Ghidra observations](../artifacts/ghidra_snapshot.json) ·
[Byte survey](../artifacts/survey.json) ·
[Cross-checks](../artifacts/cross_checks.json)

## Application flash

Subtract `0x400000` from a CPU address to obtain the flash-file offset.

| CPU addresses | Contents and evidence |
| --- | --- |
| `0x400000–0x42F186` | Application code and embedded data. Startup is at `0x400000`. The highest Ghidra function entry is `0x42F0F6`. A short populated tail remains before FF begins. |
| `0x42F186–0x42F200` | FF fill. |
| `0x42F200–0x430140` | Initialized-data source. Startup copies this entire span, including the long zero runs and the final bytes `01 00 80 00`. |
| `0x430140–0x430200` | FF fill. |
| `0x430200–0x430300` | Zero fill. |
| `0x430300–0x430BCC` | Version strings, the `M220MV` EDID, and additional data of undetermined purpose. |
| `0x430BCC–0x43FF00` | FF fill. This single run includes the `0x43E000` address where the reference image has a boot program. |
| `0x43FF00–0x43FFC0` | Zero fill. |
| `0x43FFC0–0x440000` | Application handoff and trailer. The stub writes `0x0400` to `0000:C9C0`, then the `EA` instruction at `0x43FFCF` jumps to `4000:0000` → `0x400000`. `PEGG` occurs at `0x43FFF0`. |

Startup sets `DS:SI=42F2:0000` and `ES:DI=0000:0D00`. The
`REP MOVSW` at `0x40001E` copies `0x1C40 - 0x0D00 = 0x0F40` bytes
to `0x000D00–0x001C40`. The last source byte is `0x43013F`. Ghidra
shows a read reference from the copy instruction to `0x42F200`.

The AppwithBootCode 0.60.21.40 reference had a separate flash boot
program starting at `0x43E000` and distinct application and boot handoffs.
The 0.41 survey found a single `PEGG` occurrence in flash and one handoff
in the flash tail. Ghidra labels the incoming handoff reference to
`0x400000` as a call. The encoded `EA` instruction is a far jump.
[Prior map](../../../pegasus_appwithboot/2026-12-11_120725_identify_regions/docs/result_interpretation.md)

## Low-memory capture

Ghidra maps `0000.bin` at `0x000000–0x010000`. The first `0x80` bytes
contain a vector-like structure. Four-byte segment:offset records include
targets such as `0xFF801B`, where the high-memory bytes decode as a handler
ending in `IRET`, and application targets `0x40071D` and `0x401596`.
The high-memory startup sequence at `0xFF00BB` includes writes to the
record at `0x007C`, further supporting the interpretation. This establishes
evidence for the initial slots. The full vector-table extent remains open.

The low-memory capture contains working data. Only 784 of 3,904 bytes in
the startup copy destination match the flash initializer at the same
relative offsets. The `DELL 1704FPT` EDID nevertheless matches byte for
byte at the destination predicted by the copy, `0x000D5D`. The separate
`DELL U2414H` EDID is at `0x00288D`. Its origin and runtime use remain
open. No subsection boundaries are assigned to the remaining working data.

## High-memory capture

Ghidra maps `FF00.bin` at `0xFF0000–0x1000000` under the name
`Pegasus IROM2.0`. The embedded string at `0xFF04A9` agrees with that
identification. The capture contains executable firmware and a startup
path. The physical backing and the hardware reset address remain open.

| CPU addresses | Contents and evidence |
| --- | --- |
| `0xFF0000–0xFF00BA` | 62 consecutive three-byte `E9 rel16` entries. Flash instruction `0x400659` directly calls `FF00:0063`. That table entry jumps to `0xFF7704`. |
| `0xFF00BA–0xFF00BB` | Single byte `01`, purpose unknown. |
| `0xFF00BB–0xFF863A` | Startup at the beginning, followed by mixed code and data. Includes the IROM version string and vector targets seen in the low capture. |
| `0xFF863A–0xFF8700` | FF fill. |
| `0xFF8700–0xFF8705` | Five populated bytes of unknown purpose. |
| `0xFF8705–0xFF8C52` | Zero fill. |
| `0xFF8C52–0xFF8C86` | Populated data containing `PEGG` at `0xFF8C5D`. |
| `0xFF8C86–0xFFFFE0` | Alternating fill: FF to `0xFF8D00`, zero to `0xFF8E00`, FF to `0xFFFF00`, then zero. |
| `0xFFFFE0–0xFFFFE5` | Far jump to `FF00:00BB` → `0xFF00BB`. |
| `0xFFFFE5–0x1000000` | FF fill. |

The saved Ghidra inventory reports 1,387 function entries, all in the
flash block. The jump table and high-memory startup are identified from
the captured bytes. Their relationship to the flash handoff at runtime
has yet to be traced.

## EDID records

The two flash records and two low-memory records below have valid base
checksums. The two declared CTA extensions also have valid checksums.

| CPU address | Capture | Display name | CTA extension |
| --- | --- | --- | --- |
| `0x42F25D` | Flash initialized data | `DELL 1704FPT` | — |
| `0x430360` | Flash metadata and data | `M220MV` | `0x4303E0` |
| `0x000D5D` | Low memory | `DELL 1704FPT` | — |
| `0x00288D` | Low memory | `DELL U2414H` | `0x00290D` |

## Verification scope

All three local inputs passed size and SHA-256 validation. Across the
three blocks, 19 sampled Ghidra memory windows match the corresponding
files. The application also matches Ghidra's executable hash. The
additional captures were compared to the live Ghidra blocks by sampled
windows. The analysis used read-only queries.
