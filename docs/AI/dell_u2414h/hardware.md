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

No U7 firmware dump or functional assignment is currently documented. Its
presence and identity alone do not establish which monitor subsystem uses it.

### U23

U23 is the A25L040A0-F SPI serial flash from which the repository's 512-KiB
Dell firmware image was acquired. Firmware analysis is documented in
[`firmware/a25l040a/firmware.md`](firmware/a25l040a/firmware.md).

## Evidence and limitations

The reference designators, part identities, capacities, interfaces, and
detection expectations in the table were transcribed from the board-device
comparison image supplied by the user on 2026-11-30. The Pm25LD020 JEDEC bytes
are independently supported by the existing reverse-engineered XTW100 client
documentation. No schematic, board photograph showing U7, datasheet, or U7
binary was added with this record, so U7's electrical connections and role
remain unverified.
