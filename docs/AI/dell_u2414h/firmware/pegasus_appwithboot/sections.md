# Pegasus application and boot firmware sections

Image `Pegasus_AppwithBootCode_0.60.21.40.bin` is 256 KiB. Its SHA-256 is
`15f27571fa01fd96b778f41127d6fb1f948607cc7ad56d7ca890808bda2e04a`.
This hash identifies the Pegasus image separately from the Dell PM25LD020
flash dump. Ghidra imports the image as one initialized block at `0x400000`
with the `x86:LE:16:Turbo186` language. The map follows the observed byte
layout and startup control flow. The original linker layout is unknown.
[Region-mapping experiment](../../../../../experiments/pegasus_appwithboot/2026-12-11_120725_identify_regions/docs/result_interpretation.md) ·
[PM25LD020 dump provenance](../../hardware.md#u7)

## Region map

Both columns include the start and exclude the end. Add `0x400000` to a
file offset to get the corresponding Ghidra address.

| File offsets | Ghidra addresses | Contents |
| --- | --- | --- |
| `0x00000–0x39092` | `0x400000–0x439092` | Main application code and embedded data. Application startup is at `0x400000`. |
| `0x39092–0x39100` | `0x439092–0x439100` | FF fill. |
| `0x39100–0x3A314` | `0x439100–0x43A314` | Application initialized data copied to RAM at startup. |
| `0x3A314–0x3A500` | `0x43A314–0x43A500` | FF fill followed by zeros at `0x43A400`. |
| `0x3A500–0x3B39C` | `0x43A500–0x43B39C` | Application version strings, including `Pegasus Splitter App 0.60.21.40` and `USB_TYPEC_APPLICATION`, and tables of unconfirmed purpose. |
| `0x3B39C–0x3DFC0` | `0x43B39C–0x43DFC0` | The largest FF gap, followed by zeros at `0x43DF00`. |
| `0x3DFC0–0x3E000` | `0x43DFC0–0x43E000` | Application handoff stub and trailer. |
| `0x3E000–0x3EF20` | `0x43E000–0x43EF20` | Boot code. Six far jumps precede the startup at `0x43E01E`. |
| `0x3EF20–0x3F000` | `0x43EF20–0x43F000` | FF fill. |
| `0x3F000–0x3F002` | `0x43F000–0x43F002` | Two zero bytes copied to RAM by the boot startup. |
| `0x3F002–0x3F200` | `0x43F002–0x43F200` | FF fill followed by zeros at `0x43F100`. |
| `0x3F200–0x3F337` | `0x43F200–0x43F337` | Boot-associated data, including an EDID and the `Pegasus Boot Code v1.1` string at `0x43F320`. |
| `0x3F337–0x3FFC0` | `0x43F337–0x43FFC0` | FF fill followed by zeros at `0x43FF00`. |
| `0x3FFC0–0x40000` | `0x43FFC0–0x440000` | Boot handoff stub and end trailer. |

## Initialized data and startup

The application sets `DS:SI=4391:0000` and `ES:DI=0000:0D00`. The
`REP MOVSW` at `0x40001E` copies `0x1214` bytes to RAM. That makes
`0x43A313` the last source byte. The 4,123-byte zero run beginning at
`0x4392F7` and the final two bytes `80 00` both lie inside the copied
range. The boot startup separately copies two bytes from `43F0:0000` to
`0000:0D00`.
[Turbo186 address calculation](../../../firmware/pm25ld020/segmented_addressing.md) ·
[Ghidra checks](../../../../../experiments/pegasus_appwithboot/2026-12-11_120725_identify_regions/artifacts/ghidra_snapshot.json)

| Stub | Write to `0000:C9C0` | Far jump target | Trailer marker |
| --- | --- | --- | --- |
| `0x43DFC0` | `0x0400` | `4000:0000` → `0x400000` | `PEGG` at `0x43DFF0` |
| `0x43FFC0` | `0x043A` | `43E0:001E` → `0x43E01E` | `PEGG` at `0x43FFF0` |

The hardware reset mapping, the conditions that select each stub, and the
meanings of the other trailer fields remain open.

## Embedded EDIDs

| File offset | Ghidra address | Display-name descriptor | Checksum result |
| --- | --- | --- | --- |
| `0x1D07B` | `0x41D07B` | `VGA` | Valid base block |
| `0x3918D` | `0x43918D` | `DELL 1704FPT` | Valid base block |
| `0x3F220` | `0x43F220` | `PGS_BOOT-CODE` | Valid base block and CTA extension at `0x43F2A0` |

A fourth header hit at `0x43A569` fails the base-block checksum. Which of
the valid records the firmware presents at runtime remains open.
[Byte survey](../../../../../experiments/pegasus_appwithboot/2026-12-11_120725_identify_regions/artifacts/survey.json)
