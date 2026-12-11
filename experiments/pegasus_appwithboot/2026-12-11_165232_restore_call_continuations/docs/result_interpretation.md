# Pegasus returning calls marked as terminators

At `0x41FB55`, the screenshot shows a `CALL_RETURN` override on an
actual `CALLF FF00:0063`. The next bytes, `83 C4 06` at `0x41FB5A`,
decode as `ADD SP,6`, which removes the three words pushed before the
call. The following bytes begin a store to `DS:0x18DE`. The live
function body ends at `0x41FB59`, the last byte of the call. The same
routine calls `FF00:0063` at `0x41FB31`, also followed by
`ADD SP,6`, with a gap after the call in the live listing.
[Live listing and references](../artifacts/live_ff0063_references.json)

The earlier experiment screened jumps that Ghidra represented as calls.
This experiment screens calls that Ghidra may represent as terminating
calls. Clearing the override at a matching site restores ordinary call
fall-through. The optional apply script also seeds disassembly at the
continuation when it is undefined. It does not repartition existing
function bodies.

## Coverage

The connector reported 85 incoming call references to `0xFF0063`.
The raw image contains 115 exact call encodings, including matches
outside the live reference list. **84 live-referenced calls** match both
the raw far-call encoding and an immediate positive, even `ADD SP`
cleanup. These are repair candidates. The screenshot confirms the
override at `0x41FB55`. Other candidates require the actual live
override to qualify at runtime. The batch attempts a repair only when
the live enum is `CALL_RETURN` and the inspected bytes still match.
[Address inventory](../artifacts/continuation_inventory.json)

The read-only scanner includes other callees and calls whose
continuation has a different form. Their intended control flow
requires separate review.
[Manual inspection and scripts](manual_inspection.md)
