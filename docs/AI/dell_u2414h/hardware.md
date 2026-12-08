# Dell U2414H hardware inventory

This document records board-level devices identified in the Dell U2414H and
keeps physical reference designators distinct from firmware-image names.

## External connectors

When facing the front of the monitor and looking underneath at the connector
panel, the bottom-row connectors are arranged from left to right as:

```text
3x USB 3.0 downstream | USB 3.0 upstream | audio line-out |
2x HDMI (MHL) in | DisplayPort out (MST) | Mini DisplayPort in |
DisplayPort in | AC power
```

The monitor also has a fourth USB 3.0 downstream connector on its side. The
soundbar mounting slots along the bottom are mechanical features, not
electrical connectors.

The full-size DisplayPort connector on the right of the DisplayPort group is
the input from the computer. The full-size connector on the left, beside the
HDMI connectors, is the MST output to the next monitor in a daisy chain.

This identification comes from the connector descriptions in Dell's U2414H
User's Guide; it is not a board-level trace result.

## Statement of Volatility

Dell's list of nonvolatile components was the starting point for identifying
the monitor's two serial flash devices. The table below summarizes Dell's
reported storage uses and write protections.
[Dell U2414H Statement of Volatility, Table 1](https://downloads.dell.com/manuals/all-products/esuprt_display_projector/esuprt_display/dell-u2414h_white%20papers1_en-us.pdf#page=1)

| Reference | Component | Capacity | What it stores | Remedial action |
| --- | --- | ---: | --- | --- |
| U24 | System EEPROM | 16 kbit | OSD settings and EDID for DisplayPort, Mini DisplayPort, and MHL | Software write protection |
| U21 | HDMI 1 EDID EEPROM | 2 kbit | HDMI 1 EDID | Hardware and software write protection |
| U151 | HDMI 2 EDID EEPROM | 2 kbit | HDMI 2 EDID | Hardware and software write protection |
| U23 | Serial flash | 4 Mbit | System firmware | Software write protection |
| U7 | Serial flash | 2 Mbit | System firmware | Software write protection |

## Serial flash devices

| Reference | Marked/identified part | Capacity | Interface | Expected identification | I2C fallback needed |
| --- | --- | ---: | --- | --- | --- |
| U7 | Pm25LD020 | 256 KiB (2 Mbit) | SPI | JEDEC ID | No |
| U23 | A25L040A0-F | 512 KiB (4 Mbit) | SPI | JEDEC ID | No |

### U7

U7 is identified as a Pm25LD020 SPI serial flash with a capacity of 256 KiB.
The XTW100 documentation records its expected three-byte JEDEC response as
`7f 9d 22`: `0x7f` is a continuation byte, `0x9d` is the manufacturer ID, and
`0x22` is the device ID. See
[`../xtw100/desktop_client/device_auto_detection.md`](../xtw100/desktop_client/device_auto_detection.md).

Dell identifies U7 as system firmware storage. Its subsystem assignment
remains unverified.

- Local firmware image: `bin/dell_u2414h/firmware/pm25ld020/PM25LD020_C.bin`
- Size: 262,144 bytes (256 KiB), matching the flash capacity
- SHA-256: `3ef10551ba65d2f060e6bd3592276b1510cf98638ff63b5295151072bdc969d6`
- Provenance: The user identified the image and verified matching SHA-256
  hashes across two reads. The acquisition setup and any transformations
  remain undocumented.

The [initial binary analysis](../../../experiments/pm25ld020_firmware/2026-12-08_172711_binary_analysis/docs/result_interpretation.md)
found 16-bit x86 startup code and Pegasus splitter identifiers. The exact
board-level connection between U7 and the candidate BGA remains open.

### U23

U23 is the A25L040A0-F SPI serial flash from which the repository's 512-KiB
Dell firmware image was acquired. Firmware analysis is documented in
[`firmware/a25l040a/firmware.md`](firmware/a25l040a/firmware.md).

## Candidate DisplayPort MST branch device

The large ST-marked BGA is an STDP4320-family candidate. The partial board
marking, unresolved U7 association, and vendor documentation for the candidate
device are recorded in [the STDP4320 note](stdp4320.md).

## Evidence and limitations

The reference designators, part identities, capacities, interfaces, and
detection expectations in the serial flash table were transcribed from the
board-device comparison image supplied by the user on 2026-11-30. The
reverse-engineered XTW100 client documentation independently supports the
Pm25LD020 JEDEC bytes. U7's electrical connections and subsystem assignment
remain unverified.
