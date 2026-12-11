# Pegasus function inventory

The read-only sweep produced **1,559 address-sorted review rows**, including
all **1,194** entries from the live Ghidra function listing. The rows include
possible functions, established startup and dispatch entries, and conflicts
that should remain visible during review. The Ghidra program was unchanged.
[Review CSV](../artifacts/function_review.csv) ·
[Full evidence and counts](../artifacts/inventory.json) ·
[Original Ghidra listing](../artifacts/ghidra_functions.json)

## How well the two patterns worked

The strict pattern requires either `ENTER` with nesting level zero and a
reachable `LEAVE; RETF`, or `PUSH BP; MOV BP,SP` and a reachable
`POP BP; RETF`. A far return with an immediate stack adjustment counts as
`RETF`. One matching reachable exit is sufficient for the strict column.

| Group | Entries | Either prologue | Matching epilogue and far return |
| --- | ---: | ---: | ---: |
| Direct call targets reached through decoded control flow from startup or boot dispatch | 532 | 528 (99.2%) | 528 (99.2%) |
| All supported in-image direct call targets in the sweep | 1,019 | 1,011 (99.2%) | 1,000 (98.1%) |
| Live Ghidra entries without a data or instruction-boundary conflict | 1,189 | 1,172 (98.6%) | 1,160 (97.6%) |

The startup-rooted group includes 353 `PUSH BP; MOV BP,SP` entries and
175 `ENTER` entries. Four call-backed entries use neither frame,
including `0x41F976`, which has a reachable `RETF` at `0x41F980`.
The broader call-backed group also contains a reachable `IRET` in the
code starting at `0x40025C`. Confirming its dispatch role would require
tracing the interrupt path.

## New candidates and triage

**27 direct call targets are absent from the live Ghidra function list.**
All 27 also match one of the two prologues and have the corresponding
reachable far-return epilogue. [All 27 candidates](missing_functions.md)

In the CSV their `ghidra_name` is empty,
`entry_support` starts with `direct call`, and `matching_epilogue` is
`True`.

| Candidate | Decoded callers | Reachable return |
| --- | --- | --- |
| `0x4001D2` | `0x40B94D`, `0x4274D5` | `0x400222` |
| `0x400F27` | `0x40991B` | `0x400F79` |
| `0x400FAA` | `0x4098E0` | `0x400FFE` |

Live Ghidra confirmed that `0x4001D2` has no function defined at or
containing it. Both sampled callers encode `CALLF 4000:01D2`, and the
target begins with `55 8B EC`. Ghidra also has an incoming call
reference from `0x429F31` with no function owner. That reference
illustrates how a sweep through decoded bodies can miss individual call
sites. [Ghidra spot checks](../artifacts/ghidra_spot_checks.json)

The review list identifies 325 additional pattern candidates with a
reachable return and one without a verified return. They lack the
independent support of a discovered direct call or an existing listing
entry. [List of 325 lower-confidence candidates](low_confidence_functions.md)

Five existing Ghidra entries are flagged, including three in FF
fill and two case labels that fall inside instructions decoded from
another entry. A boundary conflict records competing evidence for manual
review.

## Method and limits

The experiment verified the raw image by SHA-256 and used a fresh
Ghidra Turbo186 import at `0x400000`. The sweep covered the application
and boot code ranges and both handoff stubs. It excluded the confirmed
in-code EDID record from the candidate scan. Direct far targets were
computed from the encoded segment and offset. Body traversal followed
both conditional outcomes, stopped at an established entry boundary,
and recorded indirect transfers and unresolved exits. The startup walk
also followed direct unconditional jumps across those boundaries to
reach the next routine. No body hit the 1,500-instruction safety limit.
[Pegasus region map](../../../../docs/AI/dell_u2414h/firmware/pegasus_appwithboot/sections.md) ·
[Turbo186 addressing](../../../../docs/AI/firmware/pm25ld020/segmented_addressing.md)

The percentages measure the observed entries. Calls through unresolved
pointers, interrupt vectors, shared returns, and routines with unusual
prologues can leave additional functions undiscovered or exits
unresolved. The CSV's maximum decoded address is an extent across
visited instructions. The body can contain gaps or shared control flow.
