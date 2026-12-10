# STDP4320 internal ROM investigation

## Unresolved far calls in the PM25LD020 image

The active Ghidra import of `PM25LD020_C.bin` uses `x86:LE:16:Turbo186` and
maps the 256 KiB external flash dump at `0x400000–0x43FFFF`. A read-only
inspection of the listing confirmed one unconditional call reference at each
site below. The target addresses agree with the Turbo186 calculation
`(segment << 8) + offset` and fall outside the imported image.
[Segmented addressing](segmented_addressing.md)

| Call site | Instruction bytes | Encoded destination | CPU address |
| --- | --- | --- | --- |
| `0x400417` | `9A AD 63 00 FF` | `FF00:63AD` | `0xFF63AD` |
| `0x400434` | `9A DF 7F 00 FF` | `FF00:7FDF` | `0xFF7FDF` |
| `0x400439` | `9A A0 23 00 FF` | `FF00:23A0` | `0xFF23A0` |
| `0x40043E` | `9A 17 06 00 FF` | `FF00:0617` | `0xFF0617` |
| `0x400443` | `9A A7 05 00 FF` | `FF00:05A7` | `0xFF05A7` |
| `0x400448` | `9A CD 7D 00 FF` | `FF00:7DCD` | `0xFF7DCD` |
| `0x4005CF` | `9A B1 00 00 FF` | `FF00:00B1` | `0xFF00B1` |

Ghidra has destination labels but no function bodies for these calls. The
decompiler continues through the first six calls and shows the subsequent
in-flash call to `FUN_004003C2` at `0x40044E`. This describes static analysis
of the imported image. Whether the processor executes these calls or what
the callees do remains open.

## Internal ROM and the jump-table hypothesis

The STDP4320 datasheet describes booting from internal ROM and then
potentially transferring execution to external SPI flash. It does not identify
the `0xFFxxxx` destinations as internal ROM. The exact chip identification and
the physical association with the Dell's U7 flash also remain open.
[STDP4320 datasheet, §4.15](https://www.mouser.com/datasheet/2/936/STDP4320_03c-3105399.pdf#page=31) ·
[Dell board evidence](../../dell_u2414h/stdp4320.md#dell-u2414h-evidence-and-open-questions)

Ghidra also records direct calls to `FF00:0063`, `FF00:007B`, and
`FF00:00B1`. Those three offsets are multiples of three, which is compatible
with a table of three-byte `JMP rel16` entries. Verifying the table requires
the destination bytes. Higher offsets such as `FF00:63AD` do not share that
alignment, so the hypothesis applies only to a possible subset of the calls.

## GProbe transport and ROM readability

The linked Rizin documentation lists Serial1 and Linux DDC2Bi3 wrappers and
reports testing on a MegaChips RD1-4320 reference board. In the linked
implementation, the DDC2Bi3 wrapper opens `/dev/i2c-N` and uses 7-bit I²C
address `0x37`. Linux DRM can expose a DisplayPort connector's DDC adapter as
I²C-over-AUX. The wrapper could use that path if the Dell exposes GProbe over
I²C-over-AUX at that address. Native AUX uses different framing, for which
the linked Rizin documentation lists a wrapper as pending.
[Rizin GProbe documentation](https://wingdeans.github.io/rz-bindgen/doxygen/md_doc_gprobe.html) ·
[Rizin GProbe source](https://wingdeans.github.io/rz-bindgen/doxygen/io__gprobe_8c_source.html) ·
[Linux DRM AUX documentation](https://docs.kernel.org/gpu/drm-kms-helpers.html#display-port-helper-functions-reference) ·
[Linux I²C userspace interface](https://docs.kernel.org/i2c/dev-interface.html)

Section 4.17.2 documents GProbe-assisted **external SPI flash programming**
over UART, I²C, DisplayPort AUX, or HDMI DDC. It leaves the AUX framing and
internal ROM readability unspecified. No hardware probe was performed for
this investigation. Dell-specific GProbe access and the contents of the
`0xFFxxxx` destinations remain unverified.
[STDP4320 datasheet, §4.17.2](https://www.mouser.com/datasheet/2/936/STDP4320_03c-3105399.pdf#page=32)

## STDP4320 programming tools listed by Dr.Web

Doctor Web's Virus Monitoring Service entry `31768209` classifies the analyzed
executable as `Trojan.MulDrop20.5442`. The detection entered the virus database
on 2022-05-18, and the technical description was added on 2025-12-31. Dr.Web
reports that the executable created the following files under
`%HOMEPATH%\documents\sd4849pvtool\stdp4320\`. The roles are inferred from the
names and directory layout. [Dr.Web VMS entry](https://vms.drweb.ru/virus/?i=31768209)

| Relative path | Likely role |
| --- | --- |
| `ktdpisp.exe` | DisplayPort in-system programming utility |
| `bin\pegasus\isp_drv_pegasus_v2.0.bin` | Pegasus ISP driver payload |
| `bin\pegasus\isptemp_spi.bin` | Temporary SPI image |
| `config.ini` | Programming configuration |
| `pegasus_appwithbootcode_0.60.21.40.bin` | Pegasus application image with boot code, version 0.60.21.40 |
| `pegasus_appwithbootcode_0.60.21.42.bin` | Pegasus application image with boot code, version 0.60.21.42 |

The same entry lists a sibling `kinetic_aux-isp_tool_v7.0.0` directory with
`ktdp_aux-isp_tool.exe`, `ktdpisp.exe`, `bin\pegasus\isp_drv_pegasus_v2.0.bin`,
and `pegasus_appwithbootcode_0.60.22.24.bin`. These names provide search terms
for a legitimate distribution. Static analysis of a vendor-sourced utility
could help identify the vendor-specific DisplayPort AUX commands used for
external SPI flash programming. Whether those commands can read internal ROM
or work on the Dell U2414H remains open.
[Dr.Web VMS entry](https://vms.drweb.ru/virus/?i=31768209)

The report gives file paths observed for the flagged executable. The safety
and origin of the individual files, whether the parent detection was a false
positive, and whether any listed image matches the Dell U7 dump remain
unverified. Future analysis should use a distribution with independently
verified provenance and avoid executing the flagged sample.
