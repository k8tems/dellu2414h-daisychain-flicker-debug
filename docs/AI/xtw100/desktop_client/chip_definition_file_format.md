# XTW100 desktop-client chip-definition file format

The XTW100 desktop client loads its supported-device definitions from
`XTW100.txt`. The file is a semicolon-delimited list with one chip definition
per line and no header row.

This document describes the text-file format and records local changes made to
the chip list. For the in-memory descriptor, USB packet layout, and behavior
that uses these fields, see
[`programmer_communication_protocol.md`](programmer_communication_protocol.md).

## Line format

Each line contains seven fields in this order:

```text
name;id;total_size;page_size;algorithm;variant;erase_delay
```

| Column | Meaning |
| --- | --- |
| `name` | Display name used to identify the chip in the desktop client. |
| `id` | Three-byte device ID represented as an integer. Hexadecimal values use a `0x` prefix. For a JEDEC-ID result, the bytes are written in display order; for example, bytes `7f 9d 22` are written as `0x7F9D22`. |
| `total_size` | Total chip capacity in bytes. Existing entries use both decimal and `0x`-prefixed hexadecimal notation. |
| `page_size` | Page or transfer size in bytes. The client uses this value when selecting transfer block sizes. |
| `algorithm` | Client/programmer algorithm mode. This is an XTW100 implementation value, not a flash-datasheet property. |
| `variant` | Client/programmer algorithm variant. This is an XTW100 implementation value, not a flash-datasheet property. |
| `erase_delay` | Erase delay or polling-limit value used by the client. Its unit and exact limit semantics have not been fully established. |

The field names above are descriptive documentation; they are not present in
the file itself. The meanings of `algorithm`, `variant`, and `erase_delay`
must be established from compatible existing entries, desktop-client reverse
engineering, programmer-firmware behavior, or hardware testing. A chip
datasheet alone cannot define them.

## Local PM25LD020 patch

The original chip list did not contain the flash device used by the other Dell
monitor under investigation. The following definition was added locally:

```text
PM25LD020;0x7F9D22;0x40000;256;0;0;1000
```

The first four values were checked against the PM25LD020 datasheet. The last
three are XTW100-specific selections and were not validated by that datasheet.

| XTW100 field | Added value | Datasheet check |
| --- | ---: | --- |
| Name | `PM25LD020` | Correct |
| ID | `0x7F9D22` | Correct for the `0x9F` JEDEC-ID command |
| Total size | `0x40000` | Correct: 256 KiB / 2 Mbit |
| Page size | `256` | Correct: up to 256 bytes per Page Program |
| Algorithm | `0` | Not defined by the datasheet |
| Variant | `0` | Not defined by the datasheet |
| Erase delay/limit | `1000` | Not supported directly by the datasheet |

The `algorithm`, `variant`, and `erase_delay` values therefore remain a
compatibility assumption. Confirm read behavior first, and validate erase or
program operations separately before relying on this entry for writes.
