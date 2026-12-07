The traces coming out of the VCC legs on the two SPI chips: U7 and U23, lead to "copper islands" on the rear side of the PCB that are essentially dead ends.

<img src="../../img/U7_trace.png" width="500">
<img src="../../img/U23_trace.png" width="500">

Each VCC trace is coupled with another lane through a capacitor which leads to a copper pour on the rear side electrically connected with the GND leg on the chip.
As for the VCC power rail, it appears that there is a hidden 3.3V layer in the board that supplies electricity to it.
It appears that all the holes in the copper pour leading to GND are electrically connected, so the setup appears to be functional without an additional hidden GND layer.

<img src="../../img/VCC_GND_circuit.svg" width="400">

Moreover, I was able to verify that both the U7 and 23 chips were on the same net by conducting a continuity test on the vias adjacent to the VCC legs of the two chips.
This implies that since I was already able to extract the U23 firmware, it should be electrically equivalent and possible to extract the U7 firmware unless there's damage.
