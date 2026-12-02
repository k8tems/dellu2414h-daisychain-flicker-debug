# XTW100 firmware auto-detection: opcode 9

## Scope

This document describes how the XTW100 programmer's STM32F103 firmware handles
application opcode `0x09`. It begins where the endpoint 4 command buffer reaches
`recv_opcode_dispatcher` and follows the two detection paths that populate the
64-byte response returned to the desktop client.

This is firmware documentation. For request construction, USB timing, response
parsing, chip-table lookup, and desktop result codes, see the
[desktop-client auto-detection document](../desktop_client/device_auto_detection.md).
For the receive path from USB endpoint `0x04` to the dispatcher, see
[XTW100 USB packet flow](../usb_packet_flow.md).

## Summary

`recv_opcode_dispatcher` at `0x08001F20` switches on request byte 1 and
definitively includes case 9. That case performs two probes in order:

1. issue serial-flash identification command `0x9F` and accept a three-byte
   value other than `00 00 00` or `ff ff ff`;
2. if the first probe fails, use a software-driven two-wire/I2C-like path to
   identify address behavior and infer a capacity.

The response type in byte 4 identifies the outcome:

| Response byte 4 | Firmware outcome |
| ---: | --- |
| `0x00` | Both probes failed |
| `0x01` | Serial-flash ID accepted; bytes 0-2 contain the returned ID bytes |
| `0x02` | Fallback capacity probe succeeded; bytes 0-3 contain a little-endian capacity |

No opcode-9 path recovered in this firmware assigns response type `0x03`.

## Entry from USB command reception

The opcode-9 request uses the ordinary endpoint 4 command path:

```text
USB endpoint 0x04 OUT packet
  -> endpoint 4 callback at 0x08000B44
  -> command receive/response function at 0x08002704
  -> recv_opcode_dispatcher at 0x08001F20
  -> switch case 9 for request[1] == 0x09
```

The dispatcher receives a pointer to the request and a pointer to a response
buffer. After the dispatcher returns, the endpoint 4 receive function queues a
64-byte response through endpoint `0x85` when request byte 0 is zero, as it is
for the desktop client's `00 09` request.

## Case 9 orchestration

Case 9 occupies `0x08001FDE..0x0800203E` and performs these steps:

1. Mark shared command state active and set its transfer limit to `0x80`.
2. Copy the first `0x20` request bytes into shared state at `0x200005D8`.
3. Install the first probe's function table through `0x08003710`.
4. Invoke table slot 0 at `0x08003156`, passing request byte `0x10` as the
   speed index.
5. Invoke table slot 3 at `0x08003624`, passing the response buffer.
6. If that probe returns zero, install the fallback table through
   `0x080042D4`.
7. Invoke fallback slot 0 at `0x08003CAE` and fallback slot 3 at
   `0x0800422A`.
8. If the fallback also returns zero, write zero to response byte 4.

The algorithm and variant bytes at request offsets 2 and 3 are preserved by
the 32-byte descriptor copy. The recovered opcode-9 control flow nevertheless
tries the first probe and then the fallback in a fixed order; it does not
branch directly on those two request bytes inside case 9.

## First probe: serial-flash identification

The first probe wrapper at `0x08003624` clears response bytes 0-3, waits for a
status operation to report ready, and reads three identification bytes.

The status helper at `0x080031CC` uses command `0x05` and tests bit 0 of the
returned status byte. The identification helper at `0x080031FC` uses command
`0x9F` and copies the next three received bytes into response offsets 0-2.

The wrapper interprets these values as follows:

| Three-byte value | Result |
| --- | --- |
| `00 00 00` | Reject and try the fallback probe |
| `ff ff ff` | Reject and try the fallback probe |
| Any other value | Accept and set response byte 4 to `0x01` |

The firmware does not compare the returned ID with the chip descriptor's
configured ID. It returns the observed bytes to the desktop client, which
performs the chip-table match.

For the interpretation of all-zero, all-one, and apparently corrupted SPI
values, see [SPI identification errors](spi_errors.md).

### First-probe response layout

| Offset | Size | Firmware value |
| ---: | ---: | --- |
| `0x00` | 3 | Bytes returned after command `0x9F` |
| `0x03` | 1 | Zero from the initial four-byte clear |
| `0x04` | 1 | `0x01` |

## Fallback probe: address and capacity detection

If the serial-flash ID probe returns zero, the dispatcher installs a second
function table. Its probe at `0x0800422A` sets response byte 4 to `0x02` and
uses helpers that generate start and stop conditions, transmit bytes bit by
bit, and sample acknowledgement. Observed address bytes include `0xA0`,
`0xA1`, `0xA2`, and `0xA3`, supporting the interpretation that this is a
software-driven two-wire/I2C-like serial-memory path.

The probe first distinguishes device-address behavior. For devices requiring
capacity inference, it tests whether addresses alias at these offsets:

- `0x2000`;
- `0x8000`; and
- `0x10000`.

The alias-test helper reads the original values, writes a distinguishing test
value, checks whether two addresses refer to the same storage, and restores
the modified byte before returning. Possible capacity results written to
response bytes 0-3 include `0x100`, `0x400`, `0x2000`, `0x8000`, and
`0x10000`.

The desktop client interprets the first three response bytes as a
little-endian 24-bit capacity and searches for a descriptor whose configured
ID is zero and whose capacity matches.

## Request and response fields

| Field | Firmware use |
| --- | --- |
| Request byte `0x01` | Selects opcode 9 |
| Request bytes `0x00..0x1f` | Copied to shared descriptor/state storage |
| Request byte `0x10` | Passed to each probe family's initialization function as a speed index |
| Response bytes `0x00..0x02` | Serial-flash ID when response type is 1 |
| Response bytes `0x00..0x03` | Capacity when response type is 2 |
| Response byte `0x04` | Detection result type 0, 1, or 2 |

## Call-depth lesson

Two call layers below `recv_opcode_dispatcher` reveal the probe wrappers but
not the decisive operations. The `0x9F` transaction and fallback address-alias
test appear deeper. Four semantic layers below the dispatcher were required
to identify the commands, validity rules, capacity test, and data-restoration
behavior.

## Confidence and limitations

- The opcode-9 switch case, call sites, function-table assignments, command
  bytes, response writes, and comparisons are static firmware evidence.
- Function names other than `recv_opcode_dispatcher` are Ghidra-generated
  placeholders. Behavioral descriptions are analyst interpretations.
- The fallback is called two-wire/I2C-like because of its start/stop behavior,
  acknowledgement sampling, and address bytes. Exact supported chip families
  were not assigned in this experiment.
- Response type `0x03`, although handled by the desktop client, is not produced
  by the recovered opcode-9 paths in this firmware image.
- No hardware command was sent during this static analysis.

## Evidence provenance

- [Opcode 9 experiment plan](../../../../experiments/xtw100_firmware/2026-11-30_180637_analyze_opcode_9_handling/docs/plan.md)
- [Opcode 9 result interpretation](../../../../experiments/xtw100_firmware/2026-11-30_180637_analyze_opcode_9_handling/docs/result_interpretation.md)
- [Machine-readable opcode 9 analysis](../../../../experiments/xtw100_firmware/2026-11-30_180637_analyze_opcode_9_handling/artifacts/opcode_9_handling.json)
- [Captured Ghidra evidence](../../../../experiments/xtw100_firmware/2026-11-30_180637_analyze_opcode_9_handling/artifacts/opcode_9_ghidra_snapshot.json)
- [USB receive caller/data-flow result](../../../../experiments/xtw100_firmware/2026-11-30_174439_usb_rx_caller_dataflow_trace/docs/result_interpretation.md)
