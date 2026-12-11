# Review hidden call continuations

## Inspect the screenshot example and related sites

Activate Pegasus and paste these standalone lines into the PyGhidra console.
`gen()` prints the live override and jumps to the call. The screenshot site
`0x41FB55` comes first, followed by `0x41FB31` from the same routine.

```python
addresses = [0x41FB55, 0x41FB31, 0x400746, 0x400F70, 0x400FF5, 0x40260C, 0x40262C, 0x40264E, 0x402667, 0x4026D1, 0x40270F, 0x404A66, 0x404AF0, 0x405CF2, 0x406648, 0x4066EA, 0x4067D8, 0x406849, 0x4069DD, 0x407257, 0x40726D, 0x40729E, 0x4072F1, 0x407325, 0x407381, 0x407431, 0x407531, 0x40759C]
addresses += [0x4075CE, 0x4076AF, 0x4076D9, 0x407713, 0x40775B, 0x40776B, 0x407854, 0x407895, 0x407DA7, 0x407DE2, 0x407E0F, 0x407F59, 0x407F90, 0x4082E9, 0x408318, 0x4083B6, 0x4083F7, 0x408534, 0x4086A1, 0x408742, 0x4087DF, 0x408990, 0x409000, 0x40AA3A, 0x40B1F3, 0x40B3E9, 0x40B48F, 0x40B4EE]
addresses += [0x40C25E, 0x40C294, 0x414B4F, 0x414BB7, 0x41A78D, 0x41A7B8, 0x41A8AA, 0x41BD2C, 0x41D255, 0x41DBEF, 0x41DBFE, 0x41DC89, 0x41DC96, 0x41DCC0, 0x41DCCF, 0x41E0B4, 0x41E15D, 0x420538, 0x425C83, 0x4297C8, 0x429DD8, 0x433DCF, 0x4342A4, 0x4383D8, 0x43E18E, 0x43E27D, 0x43E799, 0x43EF08]
listing = currentProgram.getListing()
override_at = lambda addr, listing=listing: str(listing.getInstructionAt(addr).getFlowOverride()) if listing.getInstructionAt(addr) is not None else "no instruction"
visit = lambda address, goto=goTo, addr=toAddr, status=override_at: (print(f"{address:#08x}: {status(addr(address))}"), goto(addr(address)))[1]
steps = map(visit, addresses)
gen = lambda steps=steps: next(steps, None)
```

## Inspect other terminated calls

Run [scan_live_call_terminators.py](../scan_live_call_terminators.py) from
Script Manager. It prints every decoded `CALL` or `CALLF` with a live
`CALL_RETURN` override, regardless of destination. Each line reports
whether the next bytes match caller cleanup and whether a continuation
instruction is already defined. The script is read-only.

## Apply the corroborated continuation repairs

[apply_call_continuations.py](../apply_call_continuations.py) checks the
84 `FF00:0063` sites for the exact call and cleanup bytes and a live
`CALL_RETURN` override. It clears the override at matching sites and
disassembles the first continuation block where it is undefined. It
leaves other callees and explicit fall-through overrides alone.
Run it from Script Manager only when ready. It has not been run.
