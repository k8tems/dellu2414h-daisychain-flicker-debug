# XTW100 firmware interrupts

## Scope

This document maps the firmware's initial Cortex-M vector table to the
STM32F103 medium-density interrupt assignments. It records handler addresses
but does not infer handler behavior without disassembly or peripheral-register
evidence.

The table contains 59 32-bit entries occupying file offsets `0x0000` through
`0x00EB`:

- entry 0 is the initial stack pointer;
- entries 1 through 15 are Cortex-M core exception vectors;
- entries 16 through 58 represent STM32 external IRQ numbers 0 through 42.

For external interrupts, `vector index = IRQ number + 16`.

## Core vectors

| Vector | File offset | Assignment | Stored value | Code address |
| ---: | ---: | --- | ---: | ---: |
| 0 | `0x0000` | Initial stack pointer | `0x20000F48` | Not a handler |
| 1 | `0x0004` | Reset | `0x080002F5` | `0x080002F4` |
| 2 | `0x0008` | NMI | `0x080002FD` | `0x080002FC` |
| 3 | `0x000C` | HardFault | `0x080002FF` | `0x080002FE` |
| 4 | `0x0010` | MemManage | `0x08000301` | `0x08000300` |
| 5 | `0x0014` | BusFault | `0x08000303` | `0x08000302` |
| 6 | `0x0018` | UsageFault | `0x08000305` | `0x08000304` |
| 7-10 | `0x001C-0x0028` | Reserved | `0x00000000` | None |
| 11 | `0x002C` | SVCall | `0x08000307` | `0x08000306` |
| 12 | `0x0030` | DebugMonitor | `0x08000309` | `0x08000308` |
| 13 | `0x0034` | Reserved | `0x00000000` | None |
| 14 | `0x0038` | PendSV | `0x0800030B` | `0x0800030A` |
| 15 | `0x003C` | SysTick | `0x080020BF` | `0x080020BE` |

The stored handler values are odd because bit 0 selects Thumb state. The code
address shown above is the stored value with bit 0 cleared.

## External IRQ vectors

The STM32F103 interrupt names below come from the fixed medium-density device
mapping. `Default` means the vector points to the shared target at
`0x0800030E`; it does not prove whether that interrupt is enabled at runtime.

| Vector | IRQ | Assignment | Code address | Classification |
| ---: | ---: | --- | ---: | --- |
| 16 | 0 | WWDG | `0x0800030E` | Default |
| 17 | 1 | PVD | `0x0800030E` | Default |
| 18 | 2 | TAMPER | `0x0800030E` | Default |
| 19 | 3 | RTC | `0x0800030E` | Default |
| 20 | 4 | FLASH | `0x0800030E` | Default |
| 21 | 5 | RCC | `0x0800030E` | Default |
| 22 | 6 | EXTI0 | `0x0800030E` | Default |
| 23 | 7 | EXTI1 | `0x0800030E` | Default |
| 24 | 8 | EXTI2 | `0x0800030E` | Default |
| 25 | 9 | EXTI3 | `0x0800030E` | Default |
| 26 | 10 | EXTI4 | `0x0800030E` | Default |
| 27 | 11 | DMA1 channel 1 | `0x0800030E` | Default |
| 28 | 12 | DMA1 channel 2 | `0x0800030E` | Default |
| 29 | 13 | DMA1 channel 3 | `0x0800030E` | Default |
| 30 | 14 | DMA1 channel 4 | `0x0800030E` | Default |
| 31 | 15 | DMA1 channel 5 | `0x0800030E` | Default |
| 32 | 16 | DMA1 channel 6 | `0x0800030E` | Default |
| 33 | 17 | DMA1 channel 7 | `0x0800030E` | Default |
| 34 | 18 | ADC1 and ADC2 | `0x0800030E` | Default |
| 35 | 19 | USB high priority / CAN TX | `0x0800030E` | Default |
| 36 | 20 | USB low priority / CAN RX0 | `0x080006B6` | Dedicated target |
| 37 | 21 | CAN RX1 | `0x0800030E` | Default |
| 38 | 22 | CAN SCE | `0x0800030E` | Default |
| 39 | 23 | EXTI lines 5-9 | `0x0800030E` | Default |
| 40 | 24 | TIM1 break | `0x0800030E` | Default |
| 41 | 25 | TIM1 update | `0x0800232E` | Dedicated target |
| 42 | 26 | TIM1 trigger/commutation | `0x0800030E` | Default |
| 43 | 27 | TIM1 capture/compare | `0x0800030E` | Default |
| 44 | 28 | TIM2 | `0x0800030E` | Default |
| 45 | 29 | TIM3 | `0x0800030E` | Default |
| 46 | 30 | TIM4 | `0x0800030E` | Default |
| 47 | 31 | I2C1 event | `0x0800030E` | Default |
| 48 | 32 | I2C1 error | `0x0800030E` | Default |
| 49 | 33 | I2C2 event | `0x0800030E` | Default |
| 50 | 34 | I2C2 error | `0x0800030E` | Default |
| 51 | 35 | SPI1 | `0x0800030E` | Default |
| 52 | 36 | SPI2 | `0x0800030E` | Default |
| 53 | 37 | USART1 | `0x08001836` | Dedicated target |
| 54 | 38 | USART2 | `0x0800030E` | Default |
| 55 | 39 | USART3 | `0x0800030E` | Default |
| 56 | 40 | EXTI lines 10-15 | `0x0800030E` | Default |
| 57 | 41 | RTC alarm | `0x0800030E` | Default |
| 58 | 42 | USB wakeup | `0x0800030E` | Default |

## Current interpretation

Forty external IRQ entries share the probable default target at
`0x0800030E`. Three external slots have distinct targets:

- USB low-priority / CAN RX0 at `0x080006B6`;
- TIM1 update at `0x0800232E`;
- USART1 at `0x08001836`.

A distinct vector target shows that dedicated code exists, but not what that
code does or whether the interrupt is enabled. IRQ 20 is shared between USB and
CAN. USB is plausible for the XTW100, but the handler must be checked for USB
register accesses in `0x40005C00-0x40005FFF` or CAN1 register accesses in
`0x40006400-0x400067FF` before classifying it.

The roles of the TIM1 update and USART1 handlers are also unresolved. Their
configuration, status-bit tests, and hardware connections require further
analysis.

## Sources and provenance

- STMicroelectronics [RM0008 reference manual](https://www.st.com/resource/en/reference_manual/rm0008-stm32f103xx-advanced-armbased-32bit-mcus-stmicroelectronics.pdf)
- [Processor identification](processor.md)
- [Experiment plan](../../../../experiments/xtw100_firmware/2026-11-29_225428_exploratory/docs/plan.md)
- [Draft result interpretation](../../../../experiments/xtw100_firmware/2026-11-29_225428_exploratory/docs/result_interpretation.md)
- [Machine-readable vector evidence](../../../../experiments/xtw100_firmware/2026-11-29_225428_exploratory/artifacts/architecture_analysis.json)
