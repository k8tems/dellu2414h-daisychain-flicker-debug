# Dell U2414H firmware main loop

This document contains the main-loop analysis extracted from
[`firmware.md`](firmware.md). The bank-switching mechanism used by the startup
path is documented in [`bank.md`](bank.md).

## Migration provenance

This document was migrated from
`xtw100_mojibake/docs/firmware/main_loop.md`. Technical claims were retained;
repository paths and device naming were adapted for this project.

Reference image:
`bin/dell_u2414h/firmware/a25l040a/original/A25L040A0-F.bin` (512 KiB),
SHA-256
`ab82e2c2141e88909d7596f48b28c089bbede84b6416301f8397e9f41ca89085`.

## Main loop

The common reset and trampoline path and the bank-1 portion were disassembled
in Ghidra. The bank-1 control flow was validated in the `BANK_1_CODE` overlay
and independently checked against the reference-image bytes by the legacy
experiment
`xtw100_mojibake/20261125_233803_analyze_bank1_main_loop.py`. It has not yet
been validated by runtime tracing. The resulting high-confidence static
interpretation is:

```text
0x0000             reset vector
  -> 0x305C        clear internal RAM and XDATA, set the stack, and process
                   the initialization table at code address 0x0016
  -> 0x1AFE        load the banked destination 0xAF86 into DPTR
  -> 0x0820        push bank-return state and DPTR onto the stack
  -> 0x3310        write bank value 1 to internal state 0x17 and XDATA 0x1019
  -> RET           pop 0xAF86 into the program counter in the selected bank
  -> bank 1:0xAF86 application initialization
  -> bank 1:0xAFF9-0xB06B main event loop
```

The bytes near the apparent loop tail in the extracted bank-1 image decode as:

```asm
B065: LCALL 0x17EC
B068: SETB  0xA9       ; ET0 in the standard 8051 IE register
B06A: SJMP  0xAFF9     ; backward edge into the main loop
```

On this interpretation, the loop repeatedly calls firmware subsystems and
polls state while the confirmed interrupt handlers process asynchronous
events. It contains an inner polling loop from `0xAFF9` through `0xB031`,
controlled by XDATA `0x44FA`. The enclosing function begins at `0xAF86`,
includes one-time initialization through `0xAFF6`, and has no return.
`0xB06C` is the entry of a separate function.

This is strong static evidence that the bank-specific upper address range
contains executed code, but it is not yet runtime proof. The earlier
vector-led analysis did not reach it because the apparent transfer constructs
a destination on the stack and executes `RET`, rather than using a
conventional direct call or jump.

The Ghidra program maps bank 0 in the base `CODE` space and bank 1 in the
`BANK_1_CODE` overlay. Direct references within the overlay resolve to bank-1
copies, including duplicated low common code. The stack-built transfer into
`BANK_1_CODE::AF86` still has no ordinary caller cross-reference because it
enters via `RET` after switching banks.
