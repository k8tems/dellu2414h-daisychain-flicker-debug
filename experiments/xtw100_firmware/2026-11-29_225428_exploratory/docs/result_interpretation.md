# Result interpretation

Status: draft

## Outcome

The experiment supports the conclusion that the firmware is a little-endian
Arm Cortex-M image using Thumb/Thumb-2. Combining that binary evidence with the
STM32F103C8T6 provenance identifies Cortex-M3/Armv7-M as the most likely target.

## Hypothesis verification

| Hypothesis or acceptance criterion | Result | Evidence |
| --- | --- | --- |
| The first words contain a plausible stack pointer and reset vector. | Supported | The initial stack pointer is `0x20000F48`; the reset vector is `0x080002F5`, which resolves to code at `0x080002F4`. |
| The image is little-endian and uses Thumb/Thumb-2. | Supported | Little-endian values fall in the expected SRAM and flash regions, all nonzero handler pointers have the Thumb bit set, and code after the vector table begins with a Thumb-2 `LDR.W` encoding. |
| The header is a Cortex-M vector table rather than an incidental sequence. | Supported | The table contains 16 core entries followed by exactly 43 external IRQ entries, matching the STM32F103 medium-density interrupt count. |
| The exact Cortex-M core can be established from the binary alone. | Inconclusive | The binary establishes the Cortex-M profile; the Cortex-M3 identification also depends on the STM32F103C8T6 provenance. |

The complete parsed evidence is in
[`architecture_analysis.json`](../artifacts/architecture_analysis.json).

## Interpretation

The vector layout, address ranges, and instruction encoding independently
support the supplied STM32F103 identity. The match between the firmware's 43
external vectors and the device's documented 43 external IRQ channels is
particularly strong family-level corroboration.

Although the source file is 128 KiB, only its lower 64 KiB contains programmed
data. The upper half is entirely `0xFF`, and the last non-`0xFF` byte is at
offset `0xEF77`. The file is therefore best interpreted as a 64 KiB C8 firmware
image inside a padded 128 KiB programmer container, not as a banked image.

Only three external IRQ slots point to handlers other than the shared default:

- `USB_LP_CAN_RX0` points to code at `0x080006B6`;
- `TIM1_UP` points to code at `0x0800232E`;
- `USART1` points to code at `0x08001836`.

The other 40 external IRQ slots point to the same probable default handler at
`0x0800030E`. These distinct vector targets show where dedicated interrupt code
exists, but not yet what that code does. In particular, IRQ 20 is shared by USB
low-priority and CAN receive events. USB is plausible for the XTW100, but that
interpretation requires register-access evidence from the handler.

The downloaded main-flash image cannot establish whether production devices
enabled readout or write protection. Those settings reside in STM32 option
bytes outside this image and may have been applied separately during
manufacturing.

## Limitations

- Individual handlers have not yet been disassembled and classified by their
  peripheral-register accesses.
- The exact compiler, firmware version, and authorship are unknown.
- The MCU option bytes were not provided, so protection state is unknown.
- The hardware connections behind USART1 and TIM1 cannot be determined from
  the vector table alone.

## Open questions

- Does the shared `USB_LP_CAN_RX0` handler access USB registers, CAN registers,
  or both?
- What timing role does the `TIM1_UP` handler perform?
- What device or test interface is connected to USART1?
- Which startup routine configures the clock tree and peripheral enables?
