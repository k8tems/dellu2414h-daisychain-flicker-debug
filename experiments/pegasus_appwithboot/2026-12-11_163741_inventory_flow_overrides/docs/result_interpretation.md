# Pegasus flow-override review

The read-only scan found **13 direct unconditional jumps to separate
known entries**, each with a stored `UNCONDITIONAL_CALL` reference in
the live Ghidra program. Six have enough evidence to propose clearing an
existing call-style override. Seven boot dispatch or fallback sites
remain for manual review. No jump met the experiment's threshold to
add a new `CALL_RETURN` override.
[Address list and scripts](manual_inspection.md) ·
[Raw inventory](../artifacts/flow_inventory.json) ·
[Live checks](../artifacts/live_flow_checks.json)

## Evidence for the six proposed clears

Three instructions are startup transfers. `0x43DFCF` and `0x43FFCF`
are the application and boot handoffs. At `0x400047`, application
startup jumps onward after its RAM setup. None of these instructions
pushes a return address.

The other three jumps share the source routine's stack frame.
`0x40A249` transfers to code using the live SI and DL registers, with
a path to `POP DI; POP SI; LEAVE; RETF` at `0x40A502`.
`0x40A250` enters code that jumps to `0x40A4FB` before reaching
that same epilogue. `0x43302D` enters an error path that clears AX and
restores the DI and BP saved by the source routine at `0x433007`.
[Decisions](../artifacts/flow_decisions.json)

## Scope

The scan walked the mapped application and boot code from 1,548
entry seeds based on the current function list and known startup and
dispatch entries. It excluded the established EDID data inside the
application region. The scan recovered direct cross-entry jumps.
The behavior of indirect flows and the intended convention at the six
boot dispatch entries and the fallback transfer at `0x43E078` remain open.

The connector exposes stored references, so the observed call references
cannot by themselves establish each site's current override enum. The
review script prints the override from the live instruction. The bulk
script clears only a live `CALL` or `CALL_RETURN` on a byte- and
destination-matched site. It leaves a stale call reference alone if
there is no override to clear. No override or function boundary was
changed during this experiment.
