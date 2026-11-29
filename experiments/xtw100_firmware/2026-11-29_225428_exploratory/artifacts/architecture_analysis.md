# XTW100 firmware architecture analysis

## Conclusion

The firmware targets a **little-endian Arm Cortex-M profile** processor using **Thumb/Thumb-2**. The most likely core is **Arm Cortex-M3 (Armv7-M)**, with **high confidence**.

> The vector table proves a little-endian Cortex-M/Thumb target. Cortex-M3 is the most likely core when combined with the STM32F103C8T6 provenance; this binary-only test does not by itself uniquely exclude every newer Cortex-M core.

## Source image

| Property | Value |
| --- | --- |
| Path | `E:\Projects\dellu2414h-daisychain-flicker-debug\bin\xtw100\firmware\stm32f103c8t6\xtw100编程器固件.bin` |
| Size | 131072 bytes |
| SHA-256 | `4a41014bcb542dfff5fc09bdfee01f5f61e72b8fbf3ef6ef872eda75de3f9bfb` |

## Header and vector-table findings

| Finding | Value | Interpretation |
| --- | --- | --- |
| Image base | `0x08000000` | Standard STM32 flash mapping |
| Initial stack pointer | `0x20000F48` | Address in Cortex-M SRAM region |
| Reset vector | `0x080002F5` | In-image address with Thumb bit set |
| Reset-handler file offset | `0x000002F4` | Reset code location in the image |
| Vector count | 59 | 16 core vectors plus 43 external IRQ vectors |
| Nonzero handlers | 53 | All use odd Thumb-state addresses |
| Vector-table end | `0x000000EC` | Executable code begins here |
| First code bytes | `df f8 0c d0 02 f0 c4 fe 00 48 00 47 71 23 00 08` | Starts with Thumb-2 `LDR.W` |

## Endianness comparison

| Interpretation | Initial SP | Reset vector | Passed checks |
| --- | --- | --- | --- |
| Little-endian | `0x20000F48` | `0x080002F5` | 3/3 |
| Big-endian | `0x480F0020` | `0xF5020008` | 1/3 |

The little-endian interpretation produces both a valid SRAM stack pointer and an in-image Thumb reset vector. The big-endian values do not.

## Evidence

- The first little-endian word is an 8-byte-aligned address in the 0x20000000 SRAM region used by Arm Cortex-M systems.
- The second word points into the image at flash base 0x08000000 and has bit 0 set, selecting Thumb state.
- Subsequent words form the standard Cortex-M exception order followed by external IRQ handlers; every nonzero handler has the Thumb bit set.
- The big-endian interpretation fails the stack-pointer and reset-vector checks.
- The first instruction after the vector table begins DF F8 0C D0, which is a 32-bit Thumb-2 LDR.W literal-load encoding.
- The 0x08000000 flash mapping is characteristic of STM32 devices.

## Scope and limitations

The vector-table layout, address ranges, Thumb-state handler pointers, and first instruction establish a little-endian Arm Cortex-M target using Thumb/Thumb-2. The image's STM32F103C8T6 provenance supplies the device-specific link to Cortex-M3/Armv7-M. Architecture identification does not yet identify the exact firmware version, compiler, memory-map configuration, or behavior of individual interrupt handlers.
