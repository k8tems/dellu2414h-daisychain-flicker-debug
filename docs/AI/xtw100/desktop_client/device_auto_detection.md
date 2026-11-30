# XTW100 desktop-client device auto-detection

This document describes the auto-detection exchange between `XTW100.exe` and
the XTW100 programmer. It expands the detection section in
[`programmer_communication_protocol.md`](programmer_communication_protocol.md).

The behavior was reconstructed from `FUN_00405730` in the reference executable
and compared with captured USB traffic. Names such as `result_type` are
descriptive names assigned during reverse engineering.

This document covers the desktop side of the exchange. For the STM32
firmware's opcode-9 dispatcher case, serial-flash ID probe, fallback capacity
probe, and response construction, see
[`../firmware/auto_detection_opcode_9.md`](../firmware/auto_detection_opcode_9.md).

## Migration provenance

This document was migrated from
`xtw100_mojibake/docs/programmer/device_auto_detection.md`. Technical claims
were retained; repository paths and scope language were adapted for this
project. The referenced capture evidence remains in the legacy repository
until migrated.

## Summary

Auto-detection consists of one 64-byte command followed by one 64-byte
response:

```text
Host -> endpoint 0x04: 64-byte command beginning 00 09
Host waits approximately 50 ms
Host <- endpoint 0x85: 64-byte response
```

The application does not treat the response as a structured packet object. It
passes a pointer to a stack byte array to the USB functions, which overwrite
the outgoing request with the incoming response. The detection routine then
dereferences individual array offsets directly.

Only response offsets `0x00`, `0x01`, `0x02`, and `0x04` affect detection in
this application version. Offset `0x03` and offsets `0x05..0x3f` are ignored.

## Detection request

The outgoing request incorporates the currently selected chip descriptor; it
is not just a two-byte `00 09` message.

| Offset | Size | Value |
| ---: | ---: | --- |
| `0x00` | 1 | `0x00` |
| `0x01` | 1 | `0x09` (auto-detection opcode) |
| `0x02` | 1 | Selected chip's algorithm mode |
| `0x03` | 1 | Selected chip's algorithm variant |
| `0x04` | 2 | Page size, little-endian |
| `0x06` | 2 | Erase delay or polling limit, little-endian |
| `0x08` | 4 | Capacity in bytes, little-endian |
| `0x0c` | 4 | Configured chip ID integer, little-endian |
| `0x10` | 1 | Selected speed index |
| `0x11` | variable | NUL-terminated chip name |
| after name | remaining | Not deliberately initialized by the application |

The executable allocates the 64-byte request on the stack and assigns the
listed fields, but does not clear the entire array first. Captured requests
confirm that bytes after the chip name can contain stale stack data. A new
implementation should zero-fill the request for deterministic behavior unless
hardware testing finds that the firmware depends on the stale bytes.

### Example request prefix

For this hypothetical descriptor:

```text
name       = PM25LD020
id         = 0x7f9d22
capacity   = 0x00040000
page_size  = 0x0100
algorithm  = 0
variant    = 0
delay      = 0x03e8
speed      = 0
```

the deterministic prefix is:

```text
00 09 00 00 00 01 e8 03
00 00 04 00 22 9d 7f 00
00 50 4d 32 35 4c 44 30
32 30 00
```

The human-readable ID `7f 9d 22` is stored as integer `0x7f9d22` and therefore
appears as `22 9d 7f 00` in the little-endian request field.

## Detection response

The response is read directly over endpoint `0x85` into the same 64-byte array
that held the request.

| Offset | Size | Meaning |
| ---: | ---: | --- |
| `0x00` | 1 | ID or capacity byte 0 |
| `0x01` | 1 | ID or capacity byte 1 |
| `0x02` | 1 | ID or capacity byte 2 |
| `0x03` | 1 | Ignored/unknown |
| `0x04` | 1 | Detection result type |
| `0x05..0x3f` | 59 | Ignored by the desktop detection routine |

The program formats offsets `0x00..0x02` for display, but it passes the three
byte values individually to the formatting helper. It does not pass the packet
to a parser or use a cursor-based `read()` mechanism.

The direct accesses correspond to:

```c
byte0 = response[0];
byte1 = response[1];
byte2 = response[2];
result_type = response[4];
```

Relevant instructions immediately after the USB exchange include:

```asm
004058f1  MOV DL,byte ptr [EBP-0xa2]  ; response[2]
004058fa  MOV CL,byte ptr [EBP-0xa3]  ; response[1]
00405903  MOV AL,byte ptr [EBP-0xa4]  ; response[0]
0040591b  MOV CL,byte ptr [EBP-0xa0]  ; response[4]
```

## Result-type dispatch

The application does not decide success by testing whether the complete
response is zero. It switches on `response[4]`.

### Result type `0x01`: JEDEC ID

The first three bytes are interpreted as a big-endian 24-bit ID:

```c
id = response[0] << 16 |
     response[1] << 8  |
     response[2];
```

The program searches the chip table for an exact ID match. Outcomes are
distinct:

- Match found: select the matching chip and report the detector's ID-found
  state.
- No match: display/report an unsupported or unknown ID. This is not the same
  as an invalid response type.

Example:

```text
05 00 20 00 01 ...
```

is interpreted as JEDEC ID `0x050020`. The app does not regard it as a generic
zero/error response; it searches for that ID and reports that it is absent if
no table entry matches.

For a Pm25LD020, the expected bytes are:

```text
7f 9d 22 00 01 ...
```

Here `0x7f` is a JEDEC continuation byte, `0x9d` is the manufacturer ID, and
`0x22` is the device ID. For devices without continuation bytes, the
manufacturer ID is normally at response offset `0x00`. With one leading
continuation byte, it is at offset `0x01`.

### Result type `0x02`: size-only detection

The first three bytes are interpreted in the opposite order:

```c
capacity = response[2] << 16 |
           response[1] << 8  |
           response[0];
```

The program looks for a chip-table entry whose ID is zero and whose capacity
equals this value. This appears to support non-JEDEC devices identifiable only
by size or a firmware-specific capacity probe.

### Result type `0x03`: special result

The detection routine returns a distinct application state immediately. It
does not use response bytes `0x00..0x02` to select a chip in this branch. The
precise firmware meaning remains unknown.

### Other result types

Any result type other than `1`, `2`, or `3`, including zero, takes the generic
detection-failure path.

An all-zero response therefore fails because `response[4] == 0`, not because
the application compares all 64 bytes with zero.

## Three different kinds of status

It is important not to conflate the following values.

### 1. USB transport status

The low-level USB wrapper uses a separate function return value. In this
application's wrapper logic, zero indicates success and nonzero triggers a USB
error message. This value is not stored in the 64-byte firmware response.

The detection function does not robustly propagate or inspect every transport
result after calling the command wrapper, so a Python implementation should do
better: require a successful write, require a successful read of the expected
length, and reject short transfers before parsing the response.

### 2. Firmware detection result type

This is `response[4]`. Values `1`, `2`, and `3` select the branches described
above; all other values take the generic detection-failure branch.

### 3. Desktop function return value

`FUN_00405730` converts the USB-open outcome, firmware result type, and chip
table lookup into an internal application result:

| Return value | Meaning inferred from the function |
| ---: | --- |
| `0` | Could not open the USB programmer |
| `1` | Firmware result type `3` |
| `2` | Unknown/invalid firmware result type |
| `3` | Result type `1`, but the ID was not found in the table |
| `5` | Result type `2` size-based path |
| `6` | Result type `1`, and the ID was found |

These values are desktop-internal control-flow results. They are neither USB
status codes nor bytes returned by the programmer.

## Recommended Python parsing

A read-only implementation should preserve the complete response for analysis
but parse only the fields confirmed above:

```python
def parse_detection_response(response: bytes) -> dict[str, int | str]:
    if len(response) != 0x40:
        raise ValueError(f"expected 64-byte detection response, got {len(response)}")

    result_type = response[4]

    if result_type == 1:
        jedec_id = int.from_bytes(response[0:3], "big")
        return {"kind": "jedec_id", "id": jedec_id}

    if result_type == 2:
        capacity = int.from_bytes(response[0:3], "little")
        return {"kind": "capacity", "capacity": capacity}

    if result_type == 3:
        return {"kind": "special", "result_type": result_type}

    return {"kind": "failure", "result_type": result_type}
```

For diagnostics, always log all 64 response bytes even though the original
desktop program ignores most of them. Repeated captures may reveal fields used
by other application or firmware versions.

## Remaining questions

- Exact firmware meaning of result type `0x03`.
- Meaning, if any, of response offset `0x03`.
- Whether response bytes `0x05..0x3f` are always padding or contain diagnostics
  ignored by this application version.
- Whether other programmer firmware revisions use additional result types.
- Whether zero-filling the unused request bytes is accepted by every firmware
  revision.
