# Trace the U7 and U23 SPI connections

U7 (Pm25LD020) has no confirmed dump. U23 (A25L040A) yielded a firmware dump, but reads were intermittent. The earlier log records a valid U23 ID and reports reads that sometimes returned all zeros. [Prior read log](2026_11_30_22_33.md)

Surrounding circuitry could explain why U23 sometimes read successfully. The programmer might partly power the board, another device could drive a shared SPI line, or the load on the supply could make VCC dip. A marginal clip contact could produce similar symptoms. [SPI failure notes](../docs/AI/xtw100/firmware/spi_errors.md)

U23 is a useful comparison for U7 because it has both succeeded and failed. **The most useful check is what changes electrically between a good and a bad U23 read.**

- With both supplies disconnected, trace `/CS`, CLK, MOSI, and MISO from each flash. Check which signals reach the suspected controller or nearby mux and whether the flashes share a VCC rail. Mark confirmed probe points and connections on photos as they’re collected.
- Verify clip contact, then leave the U23 clip in place across repeated reads. Compare dump hashes and watch VCC and SPI at U23 during a good and bad attempt. With only the programmer supplying power, check whether the controller or mux supply rises too.
