# Turbo186 segmented addressing

The STDP4320 uses a 16-bit, 80186-compatible Turbo186 core. In its extended
addressing mode, the core forms a 24-bit address by shifting the 16-bit
segment left by eight bits and adding the offset. An ordinary 16-bit x86
disassembler can decode the instructions and still assign incorrect targets
to far calls and jumps. [STDP4320 block diagram](https://www.mouser.com/datasheet/2/936/STDP4320_03c-3105399.pdf#page=13) ·
[ZeroMips account](https://zeromips.org/posts/2023-11-18-gprobe/) ·
[Nozomi Networks analysis](https://www.nozominetworks.com/blog/reverse-engineering-obfuscated-firmware-for-vulnerability-analysis)

| Property | Conventional 8086/80186 real mode | Turbo186 extended addressing |
| --- | --- | --- |
| Register width | 16 bits | 16 bits |
| Address width | 20 bits | 24 bits |
| Linear address | `(segment << 4) + offset` | `(segment << 8) + offset` |
| Granularity of segment bases | 16 bytes | 256 bytes |
| Address of `4003:027A` | `0x402AA` | `0x40057A` |
| Address of `4000:0000` | `0x40000` | `0x400000` |

## How the addressing rule surfaced

In a November 18, 2023 firsthand account, ZeroMips describes working with
the STDP4320 in Guntermann & Drunck KVM products. Their team could disassemble
parts of the firmware in radare2, but calls across segments produced
implausible targets. The author credits Red Balloon Security's MonitorDarkly
presentation at DEF CON 24 with explaining the Turbo186's eight-bit shift
and describes adding support to radare2. The radare2 GProbe guide documents
work with the MegaChips RD1-4320 reference board. Nozomi Networks separately
describes the same far-call formula for another Turbo186 firmware image.
[ZeroMips account](https://zeromips.org/posts/2023-11-18-gprobe/) ·
[radare2 GProbe guide](https://github.com/radareorg/radare2/blob/master/doc/gprobe.md) ·
[Nozomi Networks analysis](https://www.nozominetworks.com/blog/reverse-engineering-obfuscated-firmware-for-vulnerability-analysis)

## Worked example from the PM25LD020 dump

At file offset `0x0047`, the bytes `EA 7A 02 03 40` encode a far jump
to `4003:027A`. The application image base is CPU address `0x400000`,
corresponding to file offset zero. Use `0x4003` from the instruction to
calculate the destination and subtract the image base afterward.

~~~text
CPU destination = (0x4003 << 8) + 0x027A = 0x40057A
File offset     =  0x40057A - 0x400000   = 0x057A
~~~

**The correct jump destination is file offset `0x057A`.** The bytes
`55 8B EC` there decode as `PUSH BP` followed by `MOV BP, SP`.
Using `0x4000` as the jump's segment would instead yield file offset
`0x027A`. Applying the conventional four-bit shift with a base of
`0x40000` yields `0x02AA`, the last byte of a `TEST` immediate.
[Experiment results](../../../../experiments/pm25ld020_firmware/2026-12-08_204700_find_base_addr/docs/result_interpretation.md) ·
[User retrospective](../../../../experiments/pm25ld020_firmware/2026-12-08_204700_find_base_addr/docs/steps.md#users-retrospective)

The local experiment revalidated 631 far transfers against the dump. Of the
600 targets that map into the file, the eight-bit model matched 528 exported
Ghidra entries. The four-bit model matched 11. The application base is
supported by those static checks and the startup data copy. The hardware
reset mapping remains open.
[Mapping scores](../../../../experiments/pm25ld020_firmware/2026-12-08_204700_find_base_addr/artifacts/base_scores.json)

## Disassembler settings

The 2023 ZeroMips article calls the radare2 setting `asm.seggrn`. The
GProbe guide still lists `asm.offset.segment.bits`, while the current
radare2 source registers `asm.addr.segment.bits`. Use the name defined by
the installed build. For current source, the settings are below.
[ZeroMips account](https://zeromips.org/posts/2023-11-18-gprobe/) ·
[radare2 GProbe guide](https://github.com/radareorg/radare2/blob/master/doc/gprobe.md) ·
[radare2 configuration source](https://github.com/radareorg/radare2/blob/master/libr/core/cconfig.c)

~~~text
e asm.arch=x86
e asm.bits=16
e asm.addr.segment.bits=8
~~~

Ghidra's stock 16-bit x86 Real Mode language remains useful for decoding
instructions in the base-zero file view. Correct automatic far references
require the Turbo186 segment calculation in the processor language model.
Changing the image base alone leaves the four-bit calculation in place.
[Ghidra spot checks](../../../../experiments/pm25ld020_firmware/2026-12-08_204700_find_base_addr/artifacts/ghidra_mapping_checks.json)

## Ghidra fix for Turbo186 direct far transfers

The local Ghidra `12.1.4_PUBLIC` installation registers
`x86:LE:16:Turbo186` in `x86.ldefs`. Its language files are under
`Ghidra/Processors/x86/data/languages` in the installation.

| File | Change |
| --- | --- |
| `x86.ldefs` | Register the Turbo186 variant with `turbo186.sla` and `turbo186.pspec`. Reuse `x86-16.cspec`. |
| `turbo186.pspec` | Copy `x86-16-real.pspec`, change `<segmentop>` to `(zext(base) << 8) + zext(inner)`, and remove `<segmented_address space="ram" type="real" />` so the flat RAM space can represent `0x400000`. |
| `ia.sinc` | Guard the real-mode `ptr1616` calculation with `@ifdef TURBO186`. Use `j16*0x100 + imm16` in the Turbo186 branch and keep `j16*0x10 + imm16` in the `@else` branch. The constructor supplies the decoded destination of immediate `JMPF` and `CALLF`. |
| `turbo186.slaspec` | Copy `x86.slaspec` and put `@define TURBO186 "1"` before `@include "ia.sinc"`. This selects the eight-bit shift only when compiling the Turbo186 entry point. |

Compile both entry points from the languages directory, then restart Ghidra.
These PowerShell commands use the local installation path.

~~~powershell
$ghidraInstall = 'C:\Program Files\ghidra_12.1.4_PUBLIC'
& "$ghidraInstall\support\sleigh.bat" x86.slaspec
& "$ghidraInstall\support\sleigh.bat" turbo186.slaspec
~~~

The first build regenerates the stock `x86.sla` with the four-bit shift. The
second generates `turbo186.sla` with the eight-bit shift. The user observed a
stock real-mode decoding regression before adding the guard. After the
guarded rebuild, the expected stock result for `EA 7A 02 03 40` is
`4000:02AA` (linear `0x402AA`). That final stock check remains unverified.

### PM25LD020 validation

With `x86:LE:16:Turbo186` and image base `0x400000`, Ghidra displayed
`JMPF 0x40057A` at `0x400047`. Three immediate `CALLF` instructions also
displayed the expected Turbo186 targets, but their stored cross-references
still used the four-bit calculation after a plain **Auto Analyze** rerun.
The user then selected the whole listing, ran **Clear Code Bytes**, and
reran analysis. Each of the three sites had exactly one stored unconditional
call reference, matching the decoded target and reaching an existing function.

| Callsite | Old stored reference | Verified reference after clearing and reanalysis |
| --- | --- | --- |
| `0x403ADE` | `0x4012B1` | `0x406441` |
| `0x4147D0` | `0x401794` | `0x4140C4` |
| `0x401086` | `0x402225` | `0x421215` |

Indirect far transfers, far returns, segment-relative memory accesses,
address wrapping, and decompiler behavior still need validation. The target
`0xFF00B1` of `CALLF` at `0x4005CF` lies outside the mapped flash image and
remains deferred.
