# TODO: test the other suspected GND vias

The via near the Pm25LD020 has already shown continuity to pin 4 (GND) on the
programmer breakout board with the SOIC clip installed.

Test the other nearby holes that appear to be vias in the same copper region.
Do not assume that they are grounded based only on their appearance.

- Disconnect power from both the monitor board and programmer.
- Keep the SOIC clip attached to the Pm25LD020.
- Place one multimeter probe on breakout-board pin 4 (GND).
- Touch the other probe to the exposed copper annulus around each candidate
  via; do not force the probe into the hole.
- Confirm a stable, repeatable continuity beep or near-zero resistance.
- Repeat each measurement to distinguish a missed tiny probe point from a real
  open circuit.
- Record which vias are confirmed as GND and which one is easiest to reach
  from the side while the clip is installed.

If all candidates have stable continuity to breakout pin 4, document them as
verified GND-connected vias. Calling them ground-stitching vias should remain
an interpretation unless their PCB-layer function is independently confirmed.
