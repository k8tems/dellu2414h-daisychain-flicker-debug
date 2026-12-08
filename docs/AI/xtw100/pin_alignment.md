# XTW100 pin alignment

## Scope

This document records the observed orientation used to connect the XTW100's
auxiliary adapter board, along with two reported short-circuit incidents. It
separates successful operating evidence and user observations from
reconstructed details and electrical interpretation.

The diagrams below are orientation aids. They illustrate the conventional
pin numbering of an 8-pin SPI-flash socket as viewed from above; they are not
independent measurements of the XTW100 PCB routing.

## Socket orientation and numbering

With the socket viewed from above, the lever on the left, and the lever's upper
end next to pin 1, the conventional counterclockwise numbering is:

```text
                 top of socket

     lever       pin-1 end / notch
       |              v
       |        +-------------+
       +------  |  1       8  |  <--- VCC (pin 8)
                |  2       7  |
                |  3       6  |
                |  4       5  |
                +-------------+
                   ^
                   |
                   +--- GND (pin 4)

                 viewed from above
```

For the conventional 8-pin serial-flash pinout relevant to the prior firmware
extraction, pin 4 is GND and pin 8 is VCC. The other signal assignments are not
asserted here because this document concerns alignment and the incident rather
than a complete device-specific pinout.

## Previously successful auxiliary-board alignment

The auxiliary board was previously used to extract firmware successfully when
its pin 1 was aligned with the socket's upper-left position, next to the upper
end of the lever:

```text
                 auxiliary board
                +---------------+
                |  1         8  |
                |  2         7  |
                |  3         6  |
                |  4         5  |
                +---------------+
                       ||
                       || aligned in the same orientation
                       \/
     lever     +---------------+
       |       |  1         8  |
       +-----  |  2         7  |     XTW100 socket
               |  3         6  |
               |  4         5  |
               +---------------+
```

A successful firmware extraction is strong empirical evidence that this was
the correct alignment for that auxiliary board and extraction setup. It does
not, by itself, independently prove the routing of every exposed socket or PCB
contact, because the auxiliary board may route signals between its two sides.

## Short-circuit incident

The following sequence is based on the user's recollection:

1. After the successful extraction, something prompted the user to reconsider
   or attempt to correct the previously successful alignment. The user does
   not remember what prompted that change.
2. During subsequent continuity testing, socket pin 8 and another contact
   described physically as being near or below pin 5 produced an approximately
   `2000`-ish multimeter indication rather than a continuity beep.
3. Those indications were mistakenly interpreted as identifying ground.
4. The logic analyzer's GND lead was connected to socket pin 8.
5. A short-circuit event and a burnt smell followed.

The second contact remains described by its remembered physical location. It
must not be assigned a logical pin number without additional evidence.

If the socket orientation above and the conventional serial-flash pinout are
correct, the relevant connection was:

```text
     logic analyzer                         XTW100 socket
   (USB-referenced ground)                 (viewed from above)

          GND lead  --------------------X  pin 8 / VCC
                                              |
                                              | possible VCC-to-GND
                                              | current path
                                              v
                                             GND
```

Connecting pin 8/VCC to the logic analyzer's USB-referenced ground is therefore
a plausible explanation for the short-circuit event and burnt smell. The exact
current path, the component that produced the smell, and whether permanent
damage occurred have not been independently confirmed.

### Short on the second XTW100

While double-checking the breakout board orientation on a second XTW100, the
user chose the debug GND pin on the side of the programmer as the ground
reference. The socket GND contacts appeared to lack continuity to the ground
plane by default. The user suspected that software controlled the ground
connection, but the switching mechanism was not verified.

While attaching the multimeter hook to debug GND, the user accidentally
touched the adjacent VCC pin and reported shorting the second programmer.

Before attaching probe hooks, identify the pins next to GND and check whether
any carry VCC. Disconnect USB and any other power from the programmer before
setting up a continuity check. Keep the multimeter off until the hooks are
in place. A hook can bridge adjacent pins even with the meter off.

## Interpretation of the multimeter indication

The remembered `2000`-ish indication did not establish that either contact was
ground. Its meaning depends on the multimeter mode, range, units, probe
polarity, and exact display, none of which have yet been recorded. It may have
represented a resistance, a diode-test voltage, an over-range presentation, or
another meter-specific result.

A continuity beep between a contact and a known ground reference is evidence
of a low-resistance connection under the conditions of that test. A numerical
reading without a beep must not be treated as equivalent evidence of ground.

## Confidence summary

| Statement | Evidence status |
| --- | --- |
| The upper-left pin-1 auxiliary-board alignment successfully extracted firmware | Directly reported successful operation; strong empirical evidence for the alignment |
| The user later reconsidered that alignment but does not remember why | User recollection |
| Pin 8 and a contact near or below pin 5 showed an approximately `2000`-ish indication | User recollection; meter mode and units unresolved |
| The logic-analyzer GND lead was connected to pin 8, followed by a short-circuit event and burnt smell | User recollection |
| Pin 8 was VCC under the illustrated orientation and conventional serial-flash pinout | Pinout interpretation, conditional on the assumed orientation and target interface |
| Grounding pin 8 caused the incident | Plausible electrical explanation; not independently confirmed |

