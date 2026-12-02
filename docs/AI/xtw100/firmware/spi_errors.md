# XTW100 SPI identification errors

## Scope

This document explains how the XTW100 programmer firmware treats values sampled
from an SPI flash during opcode-`0x09` auto-detection, and how constant or
apparently corrupted values should be interpreted. It distinguishes confirmed
firmware behavior from electrical hypotheses.

For the complete opcode-`0x09` control flow and its two-wire fallback, see
[Auto-detection: opcode 9](auto_detection_opcode_9.md). For desktop response
parsing and chip-table matching, see
[Desktop-client device auto-detection](../desktop_client/device_auto_detection.md).

## Confirmed firmware behavior

The serial-flash probe sends identification command `0x9f` and samples three
response bytes. The firmware applies only two validity checks:

- reject exactly `00 00 00`;
- reject exactly `ff ff ff`.

Any other three-byte value is accepted as a serial-flash identification result.
The firmware copies it to response bytes 0-2 and sets response byte 4 to `0x01`.
It does not validate the JEDEC structure and does not compare the sampled value
with the ID in the selected chip descriptor. The desktop client performs the
chip-table lookup afterward.

If the serial-flash value is rejected, the firmware attempts its software-driven
two-wire/I2C-like capacity probe. If that probe also fails, it returns result
type zero. A typical failed response therefore begins:

```text
00 00 00 00 00
            ^ response byte 4: both probes failed
```

If the fallback succeeds, response byte 4 is `0x02` and response bytes 0-3
contain a little-endian capacity. For example:

```text
00 04 00 00 02
------------ --
capacity     result type 2
```

This represents `0x400`, or 1,024 bytes. It is not an SPI ID.

## What `00 00 00` and `ff ff ff` mean

SPI has no acknowledgement phase comparable to an I2C ACK. After sending
`0x9f`, the programmer cannot directly determine whether a chip responded; it
can only inspect the levels sampled on MISO.

Consequently:

- `00 00 00` means that the programmer sampled MISO low for all 24 bits;
- `ff ff ff` means that the programmer sampled MISO high for all 24 bits.

Both patterns strongly suggest that no meaningful JEDEC response was received.
An undriven line may read high or low depending on pull resistors, leakage,
programmer circuitry, and board conditions. A line electrically stuck high or
low produces the same observation. These values are therefore evidence of an
invalid or absent response, but they do not prove that the flash actively
transmitted zeros or ones.

Possible causes include:

- the target is unpowered or held in reset or deep power-down;
- chip select does not reach the target or has the wrong polarity;
- clock, MOSI, MISO, or ground is disconnected or misaligned;
- MISO is pulled, shorted, or otherwise held at a constant level;
- write-protect or hold/reset pins are asserted in a device-dependent way;
- the selected voltage, socket routing, or physical contact is incorrect;
- surrounding in-circuit components load, clamp, or contend with the SPI bus;
- the target does not implement the expected SPI `0x9f` transaction;
- the target is a two-wire memory rather than an SPI flash; or
- the target or programmer interface is damaged.

Determining which cause applies requires electrical evidence such as voltage
measurements or a logic-analyzer capture of chip select, clock, MOSI, and MISO.
The three returned bytes alone cannot distinguish them.

## Influence of surrounding circuitry

When a flash remains connected to its original board, the programmer is not
necessarily communicating with an isolated chip. The rest of the circuit can
prevent or corrupt a response even when the flash itself is functional.
Plausible mechanisms include:

- the board's main controller drives chip select, clock, MOSI, or MISO at the
  same time as the programmer;
- another device shares MISO and fails to release it;
- pull-up, pull-down, series-resistor, level-shifter, or protection circuitry
  holds or excessively loads a signal;
- the programmer back-powers part of an otherwise unpowered board through an
  I/O or supply pin, leaving other devices in undefined states;
- the board supply and programmer supply oppose each other or establish an
  unsuitable voltage;
- reset, hold, or write-protect wiring keeps the flash in a nonresponsive
  state; or
- capacitance and long wiring degrade clock or data edges enough to cause
  incorrect sampling.

This means a constant or jumbled response obtained in circuit is not, by
itself, evidence that the flash chip is defective. Useful isolation tests are
to hold the board controller in reset, verify that only one supply powers the
target, inspect all four SPI signals with a logic analyzer, and—when safe and
appropriate—disconnect a bus signal or test the chip out of circuit. Those
actions depend on the board topology and should not be attempted without first
identifying the relevant nets and voltage domains.

## Apparently jumbled values

Because the firmware rejects only the two constant patterns, any other sampled
value is treated as a successful type-1 result, even if it is not a credible
JEDEC ID. Examples observed in legacy USB captures include:

| Response prefix | Firmware interpretation |
| --- | --- |
| `05 01 20 00 01` | Accept `05 01 20` as an SPI ID |
| `87 80 b8 00 01` | Accept `87 80 b8` as an SPI ID |
| `37 30 13 00 01` | Accept `37 30 13` as an SPI ID |
| `00 00 00 00 00` | Reject SPI result; fallback also failed |
| `00 04 00 00 02` | SPI result rejected; fallback found 1,024-byte capacity |

The first two accepted values are not XTW100 error codes. They are the raw
three bytes that the firmware sampled after the `0x9f` transaction. An
apparently jumbled value can result from a real but unsupported ID, intermittent
contact, signal-integrity or timing problems, bus contention, incorrect pin
routing, a floating MISO input, or probing a device that does not speak the
expected protocol. The USB response alone does not identify the cause.

## Interpretation guidance

Use the following confidence distinction when recording results:

- **Direct observation:** the response bytes and result type returned over USB.
- **Confirmed reverse-engineering result:** the firmware rejects only all-zero
  and all-one SPI values and accepts every other value.
- **Electrical interpretation:** a constant value likely represents an absent,
  undriven, or stuck response; a changing nonsensical value may represent noise,
  contention, timing problems, or intermittent contact.

Do not describe `00 00 00`, `ff ff ff`, or a jumbled value as proof of a
specific hardware fault without an accompanying electrical capture.

## Evidence provenance

- [Opcode-9 result interpretation](../../../../experiments/xtw100_firmware/2026-11-30_180637_analyze_opcode_9_handling/docs/result_interpretation.md)
- Legacy USB packet extraction experiment:
  `E:\Projects\xtw100_mojibake\experiments\20261127_132650_extract_programmer_usb_packets`

