# XTW100 firmware processor

## Scope

This document records the processor identification and memory assumptions used
for analysis of the XTW100 programmer firmware. The canonical input is:

`bin/xtw100/firmware/stm32f103c8t6/xtw100编程器固件.bin`

The supplied device provenance identifies the controller as an
STM32F103C8T6. Binary evidence independently establishes a little-endian Arm
Cortex-M target using Thumb/Thumb-2; the exact Cortex-M3 identification also
depends on the STM32F103 device provenance.

## Processor identification

| Property | Value | Basis |
| --- | --- | --- |
| Microcontroller | STM32F103C8T6 | Supplied device provenance |
| CPU core | Arm Cortex-M3 | ST device documentation combined with the binary's Cortex-M evidence |
| Architecture profile | Armv7-M | Cortex-M3 architecture |
| Instruction set | Thumb/Thumb-2 | Handler-pointer state bits and instruction bytes in the firmware |
| Byte order | Little-endian | Firmware header interpretation |
| Maximum CPU frequency | 72 MHz | ST device documentation; the firmware's configured clock has not yet been established |
| Embedded flash | 64 KiB | `8` density code in the part number and ST device documentation |
| Embedded SRAM | 20 KiB | ST device documentation |
| Package | LQFP48 | `C` denotes 48 pins and `T` denotes LQFP in the ordering code |
| Temperature grade | -40 to 85 °C | `6` ordering-code suffix |

The authoritative family datasheet is STMicroelectronics
[DS5319: STM32F103x8 and STM32F103xB](https://www.st.com/resource/en/datasheet/stm32f103c8.pdf).
The corresponding ST product page is
[STM32F103C8](https://www.st.com/en/microcontrollers-microprocessors/stm32f103c8.html).

## Binary evidence

The architecture-identification experiment found:

- initial stack pointer `0x20000F48`, within the Cortex-M SRAM region;
- reset vector `0x080002F5`, resolving to Thumb code at `0x080002F4`;
- 59 vector-table entries: 16 core entries and 43 external IRQ entries;
- all nonzero handler pointers have bit 0 set for Thumb state;
- code immediately after the vector table begins with a 32-bit Thumb-2
  `LDR.W` encoding;
- the big-endian interpretation does not produce plausible SRAM and flash
  addresses.

The 43 external IRQ entries exactly match the STM32F103 medium-density NVIC's
documented maximum of 43 external interrupt channels. This is strong
family-level corroboration, although it does not by itself uniquely identify
the Cortex-M3 core among every Cortex-M implementation.

See [Interrupt mapping](interrupts.md) for the complete vector table and the
currently known dedicated handler targets.

## Firmware extent

The source file is 128 KiB, but only the lower 64 KiB contains programmed
data. The upper 64 KiB is entirely `0xFF`, and the last non-`0xFF` byte is at
file offset `0xEF77`.

Treat the file as a 64 KiB STM32F103C8 flash image padded to a 128 KiB
programmer container. There is no current evidence of firmware banks.

See [Firmware image layout](image_layout.md) for the file regions, mapped
addresses, hashes, and unresolved layout questions.

## Ghidra configuration

Use the following raw-binary import settings:

| Setting | Value |
| --- | --- |
| Processor | ARM |
| Variant | Cortex |
| Size | 32-bit |
| Endianness | Little |
| Compiler specification | Default |
| Block name | `FLASH` |
| Base address | `0x08000000` |
| File offset | `0x0` |
| Length | `0x10000` |

The stored interrupt-handler values are odd because bit 0 selects Thumb state.
Clear that bit to obtain the actual code address; for example,
`0x080002F5` identifies code at `0x080002F4`.

Peripheral register names are not embedded in the firmware. Import an
STM32F103 CMSIS-SVD description into Ghidra, or correlate memory-mapped
addresses with ST's
[RM0008 reference manual](https://www.st.com/resource/en/reference_manual/rm0008-stm32f103xx-advanced-armbased-32bit-mcus-stmicroelectronics.pdf).

## Evidence provenance

- [Experiment plan](../../../../experiments/xtw100_firmware/2026-11-29_225428_exploratory/docs/plan.md)
- [Draft result interpretation](../../../../experiments/xtw100_firmware/2026-11-29_225428_exploratory/docs/result_interpretation.md)
- [Machine-readable architecture evidence](../../../../experiments/xtw100_firmware/2026-11-29_225428_exploratory/artifacts/architecture_analysis.json)
