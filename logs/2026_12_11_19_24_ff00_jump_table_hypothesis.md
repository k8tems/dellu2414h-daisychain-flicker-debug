# FF00 jump-table hypothesis

## Offset pattern

The working list from the firmware discussion contains these referenced
offsets relative to Turbo186 segment `FF00`. It is a list of observed
references and may omit other call targets.

| Group | Offsets (hex) |
| --- | --- |
| Isolated aligned offset | `000F` |
| Main cluster | `0060`, `0063`, `0066`, `006C`, `007B`, `0081`, `0084`, `0087`, `008A`, `008D`, `0090`, `0093`, `0099`, `009C`, `00A5`, `00A8`, `00AB`, `00B1` |
| Later offsets off the three-byte grid | `018D`, `05A7`, `0617` |

All 18 targets from `0060` through `00B1` are multiples of three. That
range has 28 possible slots at a stride of three. The gap between
`0066` and `006C` leaves one slot at `0069`, which has no reference
in the working list. `000F` fits the grid, with sparse evidence for the
intervening range. Skipping entries in the same grid preserves alignment,
so the three off-grid offsets need a separate explanation.

In the Pegasus image, calls to `FF00:0063` pass format strings,
including `Sig OK` from the bootloader. That supports the current
`debug_printf` interpretation and gives us an anchor for a candidate
table. The destination bytes and handler implementation are unresolved.
[Pegasus boot trace](../experiments/pegasus_appwithboot/2026-12-11_123852_trace_boot_ff00/docs/result_interpretation.md) ·
[FF00 evidence](../docs/AI/firmware/pm25ld020/STDP4320_ROM.md)

## Working hypothesis

The low aligned offsets may point to three-byte entry stubs, such as
`JMP rel16` instructions, that forward far calls to longer routines.
Under that model, the six-byte gap from `0066` to `006C` measures the
distance between two referenced entries and leaves room for an
unreferenced entry at `0069`. A Ghidra function-body size comparison
would answer a different question, since each entry can jump to a
handler of any size.

The backing memory for `FF00` remains unknown. The alignment supports
a common entry layout and gives a search pattern if the bytes are
present somewhere in the external image. It does not establish a file
offset or determine whether the bytes come from external flash or
internal ROM.

## Evidence to look for

- If the table is present in the image, look for one candidate base
  where several referenced slots contain three-byte jumps at the
  expected relative offsets. Leave unreferenced slots such as `0069`
  unconstrained.
- Decode the jump destinations and check that they reach plausible
  handlers. The destination behind `0063` should be consistent with
  how the observed callers pass format strings.
- If runtime bytes at the target addresses become available, check
  them directly for the proposed entry layout and follow the jumps.
  This would tie the byte pattern to the addresses the callers use.
