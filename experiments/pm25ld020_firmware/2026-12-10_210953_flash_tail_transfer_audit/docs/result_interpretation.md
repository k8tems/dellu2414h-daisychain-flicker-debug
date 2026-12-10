# Transfers into the flash tail

The saved listing has no function entry in `0x42F186–0x43FFFF`.
The dump contains `FF` bytes at the survey boundary. Ghidra lists
`MOV AX,0x0` at the known boot stub start, `0x43FFC0`, outside any
function body. The stub's far jump goes back to `0x400000`.

The scan found zero listed immediate far transfers to this range. An
independent sweep for the five-byte `9A` and `EA` encodings found one raw
match. The three additional rows come from listed near jumps.
[Transfer evidence](../artifacts/flash_tail_transfers.json)

| Site | Tail destination | Review |
| --- | --- | --- |
| `0x419827` | `0x437600` | The `EA` is the displacement byte of the listed `CMP` at `0x419825`. The five-byte match spans instructions and points into `FF` fill. |
| `0x420004` | `0x42FF67` | The saved listing and call reference point into 469 zero bytes. Flat relative arithmetic yields `0x41FF67`. |
| `0x420012` | `0x42FF48` | The saved listing and call reference point into 500 zero bytes. Flat relative arithmetic yields `0x41FF48`. |
| `0x420080` | `0x42FF3F` | The saved listing and call reference point into 509 zero bytes. Flat relative arithmetic yields `0x41FF3F`. |

All three near jumps belong to `FUN_0041c33e` in the saved listing. Their
`E9` opcodes encode jumps, and each has a Ghidra `CALL_RETURN` override.
The difference between the flat and listed targets is consistent with
wrapping within a 16-bit offset window. The executing CS remains
unverified at these sites. The scan covers immediate 16:16 far operands
and listed 16-bit relative jumps. Indirect transfers remain unresolved.
