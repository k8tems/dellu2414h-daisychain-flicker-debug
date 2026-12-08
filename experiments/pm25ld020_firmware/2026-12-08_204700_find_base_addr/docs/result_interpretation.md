# PM25LD020 runtime base address

The application image is linked at **CPU address 0x400000**, corresponding
to SPI flash file offset **0x00000**. The Turbo186 uses 24-bit addresses
with an eight-bit segment shift. For addresses within this mapped image,
the conversion is:

~~~text
CPU address = (segment << 8) + offset
File offset = CPU address - 0x400000
~~~

An STDP4320 developer independently describes the eight-bit shift, and
radare2's GProbe documentation uses eight segment bits for Turbo186.
[Developer account](https://zeromips.org/posts/2023-11-18-gprobe/) ·
[radare2 documentation](https://github.com/radareorg/radare2/blob/master/doc/gprobe.md)

## Evidence from the dump

All 631 exported far-transfer encodings were revalidated against the
canonical binary. Both candidate conversions map 600 targets into the
dump. With an eight-bit shift and 0x400000 base, 528 of the 600 land on
exported Ghidra entries, compared with 11 using a four-bit shift and
0x40000 base. The remaining 31 target segments 2E00 and FF00, outside
this image's range. The score measures agreement with existing analysis
entries and does not classify all unmatched destinations.

| Raw address | Turbo186 CPU address | Flash offset | Evidence |
| --- | --- | --- | --- |
| 4000:0000 | 0x400000 | 0x00000 | Target of the tail boot stub; stack and segment initialization |
| 4003:027A | 0x40057A | 0x0057A | Startup's next transfer reaches a PUSH BP / MOV BP,SP prologue |
| 4057:0D41 | 0x406441 | 0x06441 | Far call reaches a function entry |
| 413D:03C4 | 0x4140C4 | 0x140C4 | Far call reaches a function entry verified in Ghidra |
| 4211:0115 | 0x421215 | 0x21215 | Far call reaches a function entry |
| 42F2:0000 | 0x42F200 | 0x2F200 | Startup's data-copy source |

The data-copy length is 0x0F40 bytes. Starting at flash offset 0x2F200,
it ends exactly at 0x30140, where the next 192 bytes are erased FF.
This independently corroborates the addressing rule.
[Score and byte samples](../artifacts/base_scores.json) ·
[Ghidra spot checks](../artifacts/ghidra_mapping_checks.json) ·
[Steps taken](steps.md)

## Implications for Ghidra

The current base-zero import remains useful as a file-offset view. Its stock
x86 Real Mode language uses a four-bit segment shift for far references.
A base change alone cannot fix those references. The analysis identifies the
application mapping from the firmware bytes. It leaves the processor's
power-on reset address and any separate boot-time alias of the flash tail open.
