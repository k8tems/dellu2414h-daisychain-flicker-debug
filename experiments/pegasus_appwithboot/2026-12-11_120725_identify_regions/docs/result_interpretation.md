# Pegasus application and boot image regions

## Input and method

Completed on 2026-12-11 JST. Python 3.12.14 verified the 262,144-byte
`Pegasus_AppwithBootCode_0.60.21.40.bin` against the SHA-256 reported by
Ghidra, `15f27571fa01fd96b778f41127d6fb1f948607cc7ad56d7ca890808bda2e04a`.
Ghidra loaded the image as a single initialized block at `0x400000` using
`x86:LE:16:Turbo186`. File offsets below are relative to that base. Each range
includes its start and excludes its end.
[Byte survey](../artifacts/survey.json) · [Ghidra snapshot](../artifacts/ghidra_snapshot.json) · [Execution steps](steps.md)

## Region map

| File offsets | Ghidra start | Interpretation and evidence |
| --- | --- | --- |
| `0x00000–0x39092` | `0x400000` | Main application code and embedded data. Startup initializes the stack and copies the data below. The `VGA` EDID is embedded in this area. `0x39092` is the first byte of the terminal FF run. |
| `0x39092–0x39100` | `0x439092` | 110 bytes of FF before the initialized-data source. |
| `0x39100–0x3A314` | `0x439100` | Application initialized-data source. The startup copies this exact span to RAM. It includes the `DELL 1704FPT` EDID and a 4,123-byte zero run. |
| `0x3A314–0x3A500` | `0x43A314` | 236 bytes of FF followed by 256 bytes of zeros. |
| `0x3A500–0x3B39C` | `0x43A500` | Separate populated application data region. Contains `Pegasus Splitter App 0.60.21.40`, `USB_TYPEC_APPLICATION`, and tables. The full record layout and runtime consumers remain open. |
| `0x3B39C–0x3DFC0` | `0x43B39C` | 11,108 bytes of FF followed by 192 bytes of zeros. |
| `0x3DFC0–0x3E000` | `0x43DFC0` | Application handoff stub and trailer. The stub writes `0x0400` to `0000:C9C0` and executes `JMPF 4000:0000` at `0x43DFCF`. The trailer contains `PEGG` at `0x43DFF0`. |
| `0x3E000–0x3EF20` | `0x43E000` | Boot-code region. Six consecutive far jumps at the start precede the boot startup at `0x43E01E`. Ghidra lists 19 functions in the region, including the final body ending at `0x43EF1F`. |
| `0x3EF20–0x3F200` | `0x43EF20` | FF and zero fill surrounding a two-byte boot initialized-data source at `0x43F000`. The boot startup reads those two zero bytes into RAM. |
| `0x3F200–0x3F337` | `0x43F200` | Boot-associated data, including the `PGS_BOOT-CODE` EDID with one CTA extension and the `Pegasus Boot Code v1.1` string at `0x43F320`. |
| `0x3F337–0x3FFC0` | `0x43F337` | 3,017 bytes of FF followed by 192 bytes of zeros. |
| `0x3FFC0–0x40000` | `0x43FFC0` | Boot handoff stub and end trailer. The stub writes `0x043A` to `0000:C9C0` and executes `JMPF 43E0:001E` at `0x43FFCF`, which reaches `0x43E01E` using Turbo186 addressing. The trailer contains `PEGG` at `0x43FFF0`. |

These ranges describe the byte layout and observed control flow. They do not
establish the linker's original section table. The hardware reset mapping and
the conditions that select the two handoff stubs remain open. The third
`PEGG` string hit at `0x43E2FA` lies within the boot-code region.

## Application initialized data

The user's proposed end at `0x43A313` matches the startup code. At
`0x40000B`, it loads `DS=0x4391`, then sets `SI=0x0000` and
`DI=0x0D00` with `ES=0`. It computes `(0x1F14 - 0x0D00) / 2` and
executes `REP MOVSW` at `0x40001E`. Under Turbo186 addressing,
`4391:0000` maps to `0x439100`. The instruction copies `0x1214` bytes,
so the source ends at `0x43A314` exclusive. Ghidra also records a read
reference from `0x40001E` to `0x439100`.

The long zero run from `0x4392F7` to `0x43A312` exclusive is therefore
inside the initialized-data source. The final two bytes, `80 00`, are also
inside the copy. FF begins immediately afterward at `0x43A314`.

## EDID records

| File offset | Ghidra address | Display-name descriptor | Checksum |
| --- | --- | --- | --- |
| `0x1D07B` | `0x41D07B` | `VGA` | Valid base block |
| `0x3918D` | `0x43918D` | `DELL 1704FPT` | Valid base block |
| `0x3F220` | `0x43F220` | `PGS_BOOT-CODE` | Valid base block and tag-`02` extension at `0x43F2A0` |

An additional header hit at `0x3A569` fails the base-block checksum. Its
bytes occur after the application version strings. Runtime use of the
checksum-valid records has yet to be established.

## Ghidra cross-checks

The function list contains three one-byte entries in FF-only gaps at
`0x43BDCB`, `0x43F7DB`, and `0x43F822`. The surrounding bytes and
the one-byte bodies make them poor evidence for more code regions.
Ghidra's incoming reference to `0x400000` labels the branch from
`0x43DFCF` as a call, but the instruction's `EA` opcode encodes a far
jump. The firmware bytes and decoded operands establish the two handoffs.
