# XTW100 desktop-client programmer communication protocol

This document describes the USB protocol used between `XTW100.exe` and the
XTW100 programmer. It was reconstructed from the 32-bit Windows executable;
connect, failed autodetection, configuration, and a complete read have been
validated with a USB capture. Treat writes and erases as unsafe until the
relevant packet has been confirmed on hardware.

This is desktop-client and USB-protocol documentation. It does not describe
the firmware executed by the programmer's STM32F103C8T6 controller.

## Migration provenance

This document was migrated from
`xtw100_mojibake/docs/programmer/programmer_communication_protocol.md`.
Technical claims were retained; repository paths and scope language were
adapted for this project. The validation captures and experiments remain in
the legacy repository until migrated.

## Reference binary

- File: `bin/xtw100/desktop_client/XTW100.exe`
- SHA-256: `578dc0c33dd4b31dcec2b9d6fd4e976c2b678f22ced522fccb8fc091893ec8af`
- Architecture/compiler: x86 PE32, Borland C++
- USB VID:PID: `1fc8:300b`
- Expected USB manufacturer string: `www.zhifengsoft.com`
- Expected USB product string: `WinUSBComm Device`

The executable dynamically uses the legacy libusb API. On Windows, a Python
client will need a compatible PyUSB backend/driver or will need to call the
same libusb DLL through `ctypes`.

## USB transport

| Purpose | Endpoint | Direction | Timeout |
| --- | ---: | --- | ---: |
| Command packets | `0x04` | Host to programmer | 5000 ms |
| Firmware/program data | `0x05` | Host to programmer | 5000 ms |
| Responses/read data | `0x85` | Programmer to host | 5000 ms |

Command packets are always 64 bytes. Multi-byte integers placed in command
packets are little-endian. Data transfers use lengths selected from the active
chip descriptor, commonly the page size with a minimum transfer block of 64
bytes. A capture from the original application shows that only populated
command fields are deterministic: bytes after the chip name, and unused bytes
in short commands, contain stale stack data rather than guaranteed zeroes.

The endpoint numbers and timeout are confirmed by the call arguments at
`0040c220`, `0040c310`, and `0040c3ac` in the reference executable. The USB
configuration and interface numbers have not yet been identified.

## Command packet header

Every observed command packet begins with:

| Offset | Size | Meaning |
| ---: | ---: | --- |
| `0x00` | 1 | Command class or direction flag |
| `0x01` | 1 | Command opcode |
| `0x02` | 62 | Opcode-specific payload, normally zero-filled first |

The names below are descriptive names assigned during reverse engineering;
they are not names found in the firmware.

## Known opcodes

| Byte 0 | Opcode | Working name | Response | Confidence |
| ---: | ---: | --- | --- | --- |
| `0x00` | `0x05` | Begin data stream | 64 bytes for a read, then stream data | High |
| `0x00` | `0x07` | Configure/open chip | 64 bytes | High |
| `0x01` | `0x02` | Erase operation | Mode-dependent | High |
| `0x01` | `0x08` | Close/end session | None observed | High |
| `0x00` | `0x09` | Detect/read chip ID | 64 bytes from `0x85` | High |
| `0x00` | `0x0a` | Poll flash status | 64 bytes from `0x85` | High |

Other opcodes may exist in the programmer firmware but are not exercised by
this application version.

## Chip descriptor

`XTW100.exe` reads chip definitions from
`bin/xtw100/desktop_client/XTW100.txt`. Each line has this form:

See [`chip_definition_file_format.md`](chip_definition_file_format.md) for the
complete column reference and the locally added PM25LD020 definition.

```text
name;id;total_size;page_size;algorithm;variant;erase_delay
```

For example:

```text
W25X16;0xEF3015;0x200000;256;0;0;1000
```

The application stores each parsed entry in a 20-byte in-memory record:

| Record offset | Size | Field |
| ---: | ---: | --- |
| `0x00` | 4 | Pointer/reference to chip name |
| `0x04` | 4 | Three-byte ID represented as an integer |
| `0x08` | 4 | Total capacity in bytes |
| `0x0c` | 2 | Page/transfer size |
| `0x0e` | 1 | Algorithm mode |
| `0x0f` | 1 | Algorithm variant |
| `0x10` | 2 | Erase delay or erase polling limit |
| `0x12` | 2 | Unidentified/padding |

The descriptor is copied into the configure and detect packets as follows:

| Packet offset | Size | Source |
| ---: | ---: | --- |
| `0x02` | 1 | Algorithm mode |
| `0x03` | 1 | Algorithm variant |
| `0x04` | 2 | Page size, little-endian |
| `0x06` | 2 | Erase delay, little-endian |
| `0x08` | 4 | Total size, little-endian |
| `0x0c` | 4 | ID integer, little-endian |
| `0x10` | 1 | Selected speed index |
| `0x11` | remaining bytes | NUL-terminated chip name |

This layout is populated by `FUN_004022f8` for opcode `0x07` and by
`FUN_00405730` for opcode `0x09`.

### ID representation

IDs in `XTW100.txt` are written in the order normally displayed to a user. For
example, `0xEF3015` means bytes `ef 30 15`. The 32-bit integer is serialized
little-endian in the USB descriptor, so packet bytes `0x0c..0x0f` are expected
to be `15 30 ef 00` for that entry. Confirm this with a USB capture before
depending on it.

Some manufacturers use JEDEC continuation bytes. The Pm25LD020, for example,
reports `7f 9d 22`, so its table ID should be represented as `0x7F9D22`.

## Configure/open chip (`00 07`)

The application opens the USB device and sends one 64-byte descriptor packet:

```text
00 07 <chip descriptor fields> ...
```

The desktop application requests a 64-byte response from endpoint `0x85` after
this command. In the validated GD25F80 capture, the response is all zeroes. The
return value chosen by the application after sending the command depends on
the selected algorithm mode, suggesting that the programmer firmware installs
a mode-specific implementation using the two algorithm bytes.

## Detect/read ID (`00 09`)

See [`device_auto_detection.md`](device_auto_detection.md) for the complete
request layout, direct response-buffer accesses, result-type dispatch, table
matching, and the distinction between USB errors and detection errors.

Detection sends the same descriptor layout using opcode `0x09`, waits roughly
50 ms, and reads 64 bytes from endpoint `0x85`.

Observed response fields:

| Offset | Size | Meaning |
| ---: | ---: | --- |
| `0x00` | 1 | ID byte 0 or capacity byte 0, depending on result type |
| `0x01` | 1 | ID byte 1 or capacity byte 1 |
| `0x02` | 1 | ID byte 2 or capacity byte 2 |
| `0x03` | 1 | Currently unidentified |
| `0x04` | 1 | Detection result type |

Known result-type behavior in the desktop application:

| Result type | Application behavior | Interpretation |
| ---: | --- | --- |
| `0x01` | Combines bytes 0-2 as a big-endian 24-bit value and matches the chip ID table | JEDEC ID result |
| `0x02` | Combines bytes 2-0 as a 24-bit size and finds a table entry with ID zero and that capacity | Size-only/non-JEDEC result |
| `0x03` | Returns a distinct success state without matching bytes | Exact meaning unknown |
| other | Reports detection failure | Unknown/error |

For result type `0x01`, the displayed value is calculated as:

```text
id = response[0] << 16 | response[1] << 8 | response[2]
```

Consequently, a dialog showing `ID=05 00 20` means the programmer returned raw
response bytes `05 00 20`; it is not an XTW100 error code. It is not the
expected Pm25LD020 JEDEC ID (`7f 9d 22`).

## Begin streaming (`00 05`)

The application sends a command packet beginning `00 05`, then streams data
without embedding addresses in subsequent USB data blocks. For a read, it
first requests one 64-byte response from endpoint `0x85`; the validated capture
contains an all-zero response, followed by the flash data:

- For a flash read, receive blocks from endpoint `0x85`.
- For programming, send blocks to endpoint `0x05`.
- For verification, receive blocks from `0x85` and compare them locally.

This implies that opcode `0x05` resets a firmware-side stream address to zero.
The second desktop function argument passed when issuing this command does not
appear in the packet and is likely only host-side state. This interpretation
still needs a dedicated USB capture.

The transfer block size is `max(page_size, 64)` for reads and verification.
Programming uses 64-byte blocks when `page_size < 64`; otherwise it uses the
page size.

## Erase (`01 02`) and polling (`00 0a`)

Erase behavior depends on the chip's algorithm mode.

### Algorithm mode 0

The application sends:

| Offset | Value |
| ---: | ---: |
| `0x00` | `0x01` |
| `0x01` | `0x02` |
| `0x11` | `0x00` |
| `0x12` | `0x80` |

It then repeatedly sends `00 0a`, reads a response, and treats bit 0 of
`response[0]` as the busy/WIP flag. Polling stops when the bit clears or the
configured erase limit is exceeded.

### Algorithm mode 1

The application repeatedly sends `01 02`, placing a 16-bit iteration/address
value at offsets `0x11..0x12`, and advances by the configured page size until
the full device capacity has been covered. No separate polling loop was
observed in this branch.

Other algorithm modes are not handled by the erase routine examined so far.

## Close/end session (`01 08`)

The application sends a 64-byte packet beginning with `01 08` and then closes
the USB handle. Both Ghidra decompilation and the hardware capture confirm byte
0 is `0x01`; unused packet bytes contain stale stack data.

## Typical read-only flow

A conservative Python client should initially implement only:

1. Locate `1fc8:300b` and claim its interface.
2. Send `00 09` with a selected or neutral descriptor.
3. Read and preserve the complete 64-byte response.
4. Configure the confirmed descriptor using `00 07` and receive its 64-byte
   command response.
5. Send `00 05` and receive its 64-byte command response.
6. Receive exactly the configured capacity from endpoint `0x85` in
   `max(page_size, 64)` byte blocks.
7. Send `01 08` and close the device.

Do not implement erase or programming until detection and reading have been
confirmed against USB captures from the original application.

## Open questions

- USB configuration and interface numbers.
- Whether the kernel driver must be detached on non-Windows platforms.
- Exact semantics of detection result `0x03`.
- Meaning of chip record bytes `0x12..0x13`.
- Meaning of algorithm modes and variants beyond the observed `0` and `1`
  erase paths.
- Whether byte 0 is consistently a command class, direction, or target index.
- Whether opcode `0x05` supports nonzero starting addresses through state set
  by another command.
- Exact short-transfer and error behavior of the programmer firmware.

## Reverse-engineering map

Useful functions in the reference Ghidra project:

| Address | Role |
| --- | --- |
| `004022f8` | Open programmer and send opcode `0x07` descriptor |
| `00402690` | Send opcode `0x08` and close programmer |
| `0040364c` | Read flash into host buffer |
| `004038a4` | Send opcode `0x05` |
| `00403c20` | Stream host buffer to programmer |
| `00405168` | Erase and poll logic |
| `00405730` | Detect chip and interpret response |
| `00405f6c` | Read back and verify against host buffer |
| `0040bf8c` | Locate/open `1fc8:300b` USB device |
| `0040c220` | Command endpoint write, optional response read |
| `0040c310` | Data endpoint write |
| `0040c3ac` | Data/response endpoint read |
