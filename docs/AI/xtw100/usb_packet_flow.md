# XTW100 USB packet flow

## Scope

This document gives a conceptual, cross-layer view of how USB packets move
between `XTW100.exe` and the XTW100 programmer's STM32F103 firmware. It connects
the host-visible endpoint addresses to the STM32 USB registers, packet memory,
interrupt handler, and firmware callbacks.

The desktop-client endpoint mapping is confirmed by executable analysis and a
USB capture. The STM32-side flow is based on RM0008, the firmware call-graph
experiment, and a follow-up receive-buffer data-flow trace. The endpoint 4
command buffer has been followed to its application parser; the endpoint 5
stream consumer remains unresolved beyond an indirect callback.

## Host-visible transport

| Endpoint address | USB direction | Observed purpose | Firmware dispatch after a USB event |
| ---: | --- | --- | --- |
| `0x04` | OUT: PC to programmer | 64-byte command packets | Endpoint 4 callback `0x08000B44`, then command receive/dispatch at `0x08002704` |
| `0x05` | OUT: PC to programmer | Firmware/program data stream | Endpoint 5 callback `0x08000B4E`, whose receive-event path calls stream receiver `0x08002734` |
| `0x85` | IN: programmer to PC | Command responses and flash-read data | The same endpoint 5 callback, whose transmit-complete path calls transmitter `0x08002674` |

USB endpoint addresses use bit 7 for direction. Therefore `0x05` and `0x85`
are the OUT and IN directions of endpoint number 5.

These endpoint addresses are USB transport identifiers, not bytes prefixed to
the application payload and not XTW100 command opcodes. For example,
auto-detection sends a 64-byte payload beginning `00 09` *to* endpoint `0x04`;
the transmitted application payload does not begin `04 00 09`.

On the device, the USB peripheral reports which endpoint raised an event. The
firmware interrupt handler uses the endpoint number to select an entry in its
callback table, then tells that callback whether the event was receive/OUT or
transmit-complete/IN. Consequently, the relationship is not a one-to-one map
from every host-visible endpoint address to a completely separate function:
`0x05` and `0x85` share endpoint number 5 and its callback, but follow different
event paths within that callback.

Endpoint zero is used first for standard USB enumeration and control requests.
The XTW100 application protocol uses endpoints 4 and 5 after enumeration.

## Packet received from the PC

Conceptually, a command sent to endpoint `0x04` follows this path:

```text
XTW100.exe
    |
    | USB OUT packet to endpoint 4
    v
STM32 USB peripheral
    |
    | stores payload using EP4's RX buffer descriptor
    v
USB packet memory area (PMA), mapped at 0x40006000
    |
    | sets USB_EP4R.CTR_RX and the USB_ISTR.CTR summary flag
    v
USB interrupt handler at 0x080006B6
    |
    | dispatches EP4's callback with firmware-private event value 2
    v
PMA receive helper at 0x080005EC copies bytes into SRAM
    |
    v
Endpoint 4 receive function at 0x08002704
    |
    | passes the SRAM command buffer onward
    v
`recv_opcode_dispatcher` at 0x08001F20 dispatches on payload byte 1
```

Opcode `0x09` follows a confirmed case in this dispatcher. It first attempts a
serial-flash ID probe and then a two-wire/I2C-like capacity probe if the first
attempt fails. See [Firmware auto-detection: opcode 9](firmware/auto_detection_opcode_9.md)
for the case-specific control flow and response construction.

For endpoint 5 OUT data, the mechanism is the same but uses EP5's receive
buffer. The receive function at `0x08002734` accumulates data in SRAM and then
passes completed chunks to a configured function pointer whose target remains
unresolved.

## Packet sent to the PC

A response or flash-data block sent through endpoint `0x85` follows the reverse
path:

```text
Firmware prepares bytes in ordinary SRAM
    |
    | copies bytes into EP5's PMA transmit buffer
    | writes the transmit byte count in EP5's buffer descriptor
    | marks EP5 transmit status ready/valid
    v
STM32 USB peripheral
    |
    | host requests an IN packet from endpoint 0x85
    | hardware transmits bytes from PMA
    v
XTW100.exe receives the response or data block
    |
    | hardware sets USB_EP5R.CTR_TX after completion
    v
USB interrupt handler dispatches EP5's callback with event value 3
```

## Registers versus buffers

There is no single USB data register containing a command or response. Control
and payload storage are separated:

| Component | Role |
| --- | --- |
| `USB_EPnR` | Configures endpoint `n`, controls TX/RX readiness, and reports completed transfers |
| `USB_ISTR` | Reports USB-wide events and identifies the endpoint requesting service |
| `USB_CNTR` | Controls the peripheral and enables USB interrupts |
| `USB_DADDR` | Holds the device address assigned during enumeration |
| `USB_BTABLE` | Locates the endpoint buffer-descriptor table in PMA |
| Endpoint buffer descriptor | Holds the endpoint's TX/RX PMA addresses and byte counts |
| USB PMA at `0x40006000` | Holds the actual USB packet payload bytes |
| Ordinary SRAM | Holds firmware state and application-level command, response, or streaming buffers |

The endpoint registers signal that data is ready or complete; the PMA contains
the bytes. Firmware generally copies between PMA and ordinary SRAM rather than
parsing a command directly from `USB_EPnR`.

## Label provenance

- Endpoint addresses `0x04`, `0x05`, and `0x85` are observed desktop-client
  transport values.
- Endpoint, IN, OUT, SETUP, and endpoint-zero control behavior are USB
  specification concepts.
- `USB_EPnR`, `USB_ISTR`, `USB_CNTR`, `USB_DADDR`, `USB_BTABLE`, `CTR_RX`, and
  `CTR_TX` are STM32 RM0008 names.
- Callback values `2` and `3` are constants observed in this firmware. Their
  descriptions as OUT/RX and IN/TX are analyst interpretations derived from
  the STM32 flags tested at their call sites.
- The endpoint 4 SRAM command-buffer path to `recv_opcode_dispatcher` at
  `0x08001F20` is confirmed
  by the receive-caller data-flow experiment. The endpoint 5 consumer remains
  an unresolved indirect call.

## Related evidence

- [Desktop-client programmer protocol](desktop_client/programmer_communication_protocol.md)
- [Device auto-detection exchange](desktop_client/device_auto_detection.md)
- [Firmware auto-detection: opcode 9](firmware/auto_detection_opcode_9.md)
- [XTW100 firmware interrupts](firmware/interrupts.md)
- [USB IRQ call-graph experiment](../../../experiments/xtw100_firmware/2026-11-30_152846_usb_irq_call_graph/docs/result_interpretation.md)
- [USB RX caller/data-flow experiment](../../../experiments/xtw100_firmware/2026-11-30_174439_usb_rx_caller_dataflow_trace/docs/result_interpretation.md)
- [Opcode 9 handling experiment](../../../experiments/xtw100_firmware/2026-11-30_180637_analyze_opcode_9_handling/docs/result_interpretation.md)
- STMicroelectronics [RM0008 reference manual](https://www.st.com/resource/en/reference_manual/rm0008-stm32f103xx-advanced-armbased-32bit-mcus-stmicroelectronics.pdf)
