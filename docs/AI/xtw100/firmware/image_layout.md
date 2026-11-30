# XTW100 firmware image layout

## Scope

This document describes the file extent and address mapping established for
the canonical XTW100 firmware image:

`bin/xtw100/firmware/stm32f103c8t6/xtw100编程器固件.bin`

It distinguishes bytes present in the downloaded container from memory that
exists on the STM32F103C8.

## Source identity

| Property | Value |
| --- | --- |
| File size | 131072 bytes (`0x20000`) |
| SHA-256 | `4A41014BCB542DFFF5FC09BDFEE01F5F61E72B8FBF3EF6EF872EDA75DE3F9BFB` |
| Lower 64 KiB SHA-256 | `B6EDDFAC0864A97CDA11378EBAD65AEC2A7D5079529007CB3C0709A912731578` |
| Upper 64 KiB state | Entirely `0xFF` |
| Last non-`0xFF` byte | File offset `0xEF77` |

## File regions

| File offsets | Mapped addresses | Interpretation |
| --- | --- | --- |
| `0x00000-0x000EB` | `0x08000000-0x080000EB` | Initial Cortex-M vector table, 59 entries |
| `0x000EC-0x0EF77` | `0x080000EC-0x0800EF77` | Programmed content; code and data boundaries are not yet classified |
| `0x0EF78-0x0FFFF` | `0x0800EF78-0x0800FFFF` | Erased trailing space within the C8's 64 KiB flash range |
| `0x10000-0x1FFFF` | Not mapped for the C8 import | Container padding, entirely `0xFF` |

The reset vector contains `0x080002F5`. Clearing the Thumb-state bit gives the
reset-handler code address `0x080002F4`, corresponding to file offset
`0x002F4`.

The end of the vector table is file offset `0x00EC`. The first four bytes after
the table are `DF F8 0C D0`, a 32-bit Thumb-2 `LDR.W` encoding.

## Device memory assumptions

| Region | Address range | Size | Status |
| --- | --- | ---: | --- |
| Embedded flash | `0x08000000-0x0800FFFF` | 64 KiB | Backed by the lower 64 KiB of the file |
| Embedded SRAM | `0x20000000-0x20004FFF` | 20 KiB | Not stored in the firmware file |
| Peripheral space | `0x40000000` and above | Memory mapped | Not stored in the firmware file |
| System memory and option bytes | Separate STM32 information regions | Not part of this image | Not available in the canonical input |

The initial stack pointer is `0x20000F48`, which falls within the documented
SRAM range. Its value does not imply that the remaining SRAM is absent; it is
the stack location selected by this firmware's link/runtime configuration.

## Banks and padding

There is no current evidence that this image contains firmware banks. The
STM32F103C8 has 64 KiB of documented flash arranged as 1 KiB erase pages. The
additional 64 KiB in the downloaded file is uniform erased-value padding, not
a second mapped bank.

Import the image into Ghidra as a `FLASH` block at `0x08000000` with file
offset `0x0` and length `0x10000`. Importing length `0x20000` would represent
the container padding as device flash and would be misleading for the C8.

## Unresolved layout questions

- Code, literal pools, constants, and any writable-data initializers have not
  yet been divided into semantic regions.
- No custom bootloader or persistent-data region has been identified.
- The option-byte contents controlling readout and write protection were not
  supplied and cannot be recovered from this main-flash image.

## Sources and provenance

- STMicroelectronics [DS5319 datasheet](https://www.st.com/resource/en/datasheet/stm32f103c8.pdf)
- STMicroelectronics [PM0075 flash programming manual](https://www.st.com/resource/en/programming_manual/cd00283419-stm32f10xxx-flash-memory-microcontrollers-stmicroelectronics.pdf)
- [Processor identification](processor.md)
- [Interrupt mapping](interrupts.md)
- [Experiment plan](../../../../experiments/xtw100_firmware/2026-11-29_225428_exploratory/docs/plan.md)
- [Draft result interpretation](../../../../experiments/xtw100_firmware/2026-11-29_225428_exploratory/docs/result_interpretation.md)
- [Machine-readable architecture evidence](../../../../experiments/xtw100_firmware/2026-11-29_225428_exploratory/artifacts/architecture_analysis.json)
