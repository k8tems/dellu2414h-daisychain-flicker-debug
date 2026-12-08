# Firmware extraction sanity checks

## Is the SOIC clip connected to the SPI chip properly?

Use an unpowered continuity test to verify that every required programmer
signal reaches the corresponding physical flash pin through the cable and
SOIC clip.

Before testing:

1. Disconnect power from the target board.
2. Disconnect any separate target-board supply.
3. Ensure that the programmer is not supplying the target.
4. Confirm the flash pinout from its datasheet rather than assuming a generic
   SOIC-8 pinout.

With the clip attached, use a multimeter in continuity or low-resistance mode
to test each complete path:

| Programmer or breakout signal | Corresponding flash pin |
| --- | --- |
| `/CS` | Flash `/CS` leg |
| MISO | Flash MISO leg |
| `/WP` | Flash `/WP` leg |
| GND | Flash GND leg |
| MOSI | Flash MOSI leg |
| CLK | Flash CLK leg |
| `/HOLD` or `/RESET` | Corresponding flash leg |
| VCC | Flash VCC leg |

Fully seat the SOIC clip against the board so its contacts reach the flash
legs. In the reported setup, an inexpensive clip only made reliable contact
when pressed firmly all the way down against the board.

Place one meter probe on the programmer-side or breakout-board contact and the
other directly on the corresponding flash leg or on a separate board test
point connected to that leg. Do not place the second probe on the clip jaw:
pressing the jaw with the probe can temporarily improve a poor contact and
produce a misleading pass.

A good path should have a stable low resistance or continuity indication.
Gently move the cable and clip while observing the meter. The reading should
remain stable; intermittent or changing readings suggest misalignment, poor
clip pressure, contamination, oxidation, a damaged conductor, or another
mechanical contact problem.

An unpopulated breakout board can verify continuity through an individual
cable conductor when both ends of that conductor are accessible. It cannot by
itself verify contact with the legs of the actual flash chip. Testing from the
programmer or breakout contact to the physical flash leg verifies the complete
cable-and-clip path used in the real setup.

On the XTW100 setup checked, the programmer's socket GND contacts did not
show continuity to the ground plane in the default state. Use the breakout
board pins as the programmer-side probe points for end-to-end continuity
testing. For GND, probe from breakout pin 4 to the flash GND leg or a verified
GND test point on the target board. See [XTW100 pin alignment](../xtw100/pin_alignment.md#short-on-the-second-xtw100).

Also check for unintended continuity between adjacent clip conductors, while
recognizing that components on a populated target board may legitimately
create resistance paths between flash pins. Interpret cross-pin measurements
using the local board topology rather than treating every meter indication as
a short circuit.

Continuity establishes a DC conductive path; it does not prove that SPI edges
are clean during operation. A marginal contact can pass a multimeter test but
still distort `/CS`, CLK, MOSI, or MISO. After continuity passes, capture those
four signals at the flash legs with a voltage-compatible logic analyzer while
the programmer performs an identification or read transaction. For the
XTW100-specific interpretation of constant and apparently corrupted
auto-detection responses, see
[XTW100 SPI identification errors](../xtw100/firmware/spi_errors.md).

### Pm25LD020 GND test point

A small exposed hole near the Pm25LD020 was tested with the board unpowered.
Continuity was observed between this point and pin 4, GND, on the programmer
breakout board while the SOIC clip was installed. The point is therefore a
verified GND-connected test point for this setup. Its appearance is consistent
with a plated PCB via, so this document refers to it as the **GND via**.

![Close-up of the GND-connected via near the Pm25LD020](../../img/hole_under_Pm25LD020.png)

The via remains accessible from the side while the clip covers the flash pins.
Touch the exposed copper annulus around the via with a fine probe; do not force
the probe into the hole. Because the via is very small, magnification and
several placement attempts may be required before the meter beeps. A missed
beep during placement is not by itself evidence of a bad clip connection.
Confirm the result only after obtaining stable continuity while the probe is
visibly on the copper annulus.

In the following overview, the red arrow identifies the location of the small
GND via and shows the direction and angle from which to approach it with the
probe:

![Red arrow marking the Pm25LD020 GND-via location and the direction from which to probe it](../../img/probing_Pm25LD020_ground_via.png)

This provides a practical complete-path check:

```text
breakout pin 4 -> cable -> SOIC clip -> flash GND pin -> PCB GND -> GND via
```

Keep the board and programmer unpowered during this continuity test. This
observation verifies the GND path only; other clip conductors require their own
electrically connected and physically accessible test points.

