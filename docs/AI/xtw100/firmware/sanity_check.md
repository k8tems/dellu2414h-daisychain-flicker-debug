# XTW100 firmware investigation sanity checks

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

Also check for unintended continuity between adjacent clip conductors, while
recognizing that components on a populated target board may legitimately
create resistance paths between flash pins. Interpret cross-pin measurements
using the local board topology rather than treating every meter indication as
a short circuit.

Continuity establishes a DC conductive path; it does not prove that SPI edges
are clean during operation. A marginal contact can pass a multimeter test but
still distort `/CS`, CLK, MOSI, or MISO. After continuity passes, capture those
four signals at the flash legs with a voltage-compatible logic analyzer while
the XTW100 performs AutoDetect. See [SPI identification errors](spi_errors.md)
for interpretation of constant and apparently corrupted responses.

