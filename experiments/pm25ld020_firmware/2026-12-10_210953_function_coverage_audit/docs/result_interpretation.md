# Function coverage and disassembly gaps

The saved Ghidra program contained 1,380 functions. The scan found four
undefined ranges inside function bodies and ten short undefined ranges
between ranges of the same body. Three ranges contain one byte.

| Address | Function in saved listing | Byte |
| --- | --- | --- |
| `0x4002DD` | `far_memcmp` | `90` |
| `0x400CC5` | `FUN_00400cac` | `59` |
| `0x400CE1` | `FUN_00400cc8` | `59` |

The preceding listed instruction has no recorded fall-through into any
of the 14 gaps. The gaps include two 36-byte zero runs in recorded
function bodies. The report preserves body ownership and raw bytes for
manual interpretation before changing an instruction boundary.

The missing-entry scan reported 37 candidates. Twenty-four had listing
call evidence or passed Ghidra's pseudo-subroutine check. Thirteen
conflicted with existing code units or pointed into fill. The report
retains Ghidra's near-call targets as hypotheses where the source CS is
unknown. Neither recognizable frame setup nor the pseudo-subroutine
check establishes a real entry in isolation. The scan can miss undecoded
frameless routines and wrong decodes that cover all their bytes.
[Function coverage evidence](../artifacts/function_coverage.json)
