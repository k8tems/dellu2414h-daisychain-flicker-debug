#@runtime PyGhidra

from collections import Counter

from ghidra.program.model.listing import FlowOverride


# Site, expected default destination, and instruction bytes from flow_decisions.json.
CLEAR_OVERRIDES = (
    (0x400047, 0x4005AD, "ea ad 02 03 40"),
    (0x40A249, 0x40A3A0, "e9 54 01"),
    (0x40A250, 0x40A38E, "e9 3b 01"),
    (0x43302D, 0x43313F, "e9 0f 01"),
    (0x43DFCF, 0x400000, "ea 00 00 00 40"),
    (0x43FFCF, 0x43E01E, "ea 1e 00 e0 43"),
)


def clear_one(program, site, target, expected_hex):
    space = program.getImageBase().getAddressSpace()
    address = space.getAddress(site)
    instruction = program.getListing().getInstructionAt(address)
    if instruction is None:
        return "skipped", "no instruction at this address"

    actual_bytes = bytes(int(value) & 0xff for value in instruction.getBytes())
    if actual_bytes != bytes.fromhex(expected_hex):
        return "skipped", f"instruction bytes changed ({actual_bytes.hex(' ')})"
    if tuple(instruction.getDefaultFlows()) != (space.getAddress(target),):
        return "skipped", "the default flow destination changed"
    if instruction.isFallThroughOverridden():
        return "skipped", "an explicit fall-through override also exists"

    override = instruction.getFlowOverride()
    if override == FlowOverride.NONE:
        return "already default", "no flow override set"
    if override not in (FlowOverride.CALL, FlowOverride.CALL_RETURN):
        return "skipped", f"preserving {override}"
    instruction.setFlowOverride(FlowOverride.NONE)
    return "cleared", str(override)


def apply_flow_overrides(program, monitor):
    counts = Counter()
    transaction = program.startTransaction("Restore Pegasus direct branches")
    completed = False
    try:
        for site, target, expected_hex in CLEAR_OVERRIDES:
            monitor.checkCancelled()
            result, detail = clear_one(program, site, target, expected_hex)
            counts[result] += 1
            print(f"{site:#08x}: {result} ({detail})")
        completed = True
    finally:
        program.endTransaction(transaction, completed)

    print(f"Cleared {counts['cleared']}, already default {counts['already default']}, "
          f"skipped {counts['skipped']}.")
    return counts


if __name__ == "__main__":
    apply_flow_overrides(currentProgram, monitor)
