# CH347 pin alignment

![CH347 programmer with a purple PCB, green ZIF socket, and USB-A plug](ch347-programmer.png)

## 25-series SPI flash position

View the programmer from above with the lever hinge at the top and the USB
plug at the bottom. Insert the 8-pin breakout board into the lower half of
the ZIF socket, closest to USB. Pin 1 goes in the upper-left hole of that
half, so the pin-1 end of the breakout faces the lever.

```text
           Lever hinge

           Unused half
             ·     ·
             ·     ·
             ·     ·
             ·     ·

          25-series half
       CS#   1     8   VCC
      MISO   2     7   HOLD#
       WP#   3     6   CLK
       GND   4     5   MOSI

             USB plug
```

The setup checks on this unit showed continuity from breakout pin 4 to the
side debug GND pin and 3.3 V between breakout pin 8 and pin 4. MOSI, CLK, and
CS# each measured 3.3 V relative to GND. The diagram applies to the board
layout shown above. [Annotated CH347 socket photo](https://quantum5.ca/2026/08/16/fixing-bricked-amd-7040-series-framework-13-laptop-with-20-tools/#connecting-the-chip)

## USB communication on Windows

USB communication with the programmer was done through `flashrom.exe` using
its `ch347_spi` backend. The bundled desktop client could not start because
a required DLL was missing.

```powershell
.\flashrom.exe -p ch347_spi -V
```
