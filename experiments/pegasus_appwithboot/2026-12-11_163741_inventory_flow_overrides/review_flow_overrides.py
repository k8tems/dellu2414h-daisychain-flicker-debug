#@runtime PyGhidra

# Paste these lines into the PyGhidra console, then call gen().
REVIEW_SITES = [(0x400047, 0x4005AD, "clear a call-style override"), (0x40A249, 0x40A3A0, "clear a call-style override"), (0x40A250, 0x40A38E, "clear a call-style override"),]
REVIEW_SITES += [(0x43302D, 0x43313F, "clear a call-style override"), (0x43DFCF, 0x400000, "clear a call-style override"), (0x43E000, 0x43E928, "manual review only"),]
REVIEW_SITES += [(0x43E005, 0x43EC96, "manual review only"), (0x43E00A, 0x43EBC1, "manual review only"), (0x43E00F, 0x43E588, "manual review only"),]
REVIEW_SITES += [(0x43E014, 0x43E2E7, "manual review only"), (0x43E019, 0x43E2EF, "manual review only"), (0x43E078, 0x43EE44, "manual review only"),]
REVIEW_SITES += [(0x43FFCF, 0x43E01E, "clear a call-style override"),]

override_name = lambda instruction: str(instruction.getFlowOverride()) if instruction is not None else "no instruction"
override_at = lambda site, listing=currentProgram.getListing(), address_of=toAddr, name=override_name: name(listing.getInstructionAt(address_of(site)))
describe_site = lambda index, site, target, action, override=override_at, total=len(REVIEW_SITES): print(f"{index}/{total} {site:#08x} -> {target:#08x}: {action}. Current override: {override(site)}.")
visit_site = lambda item, describe=describe_site, jump=goTo, address_of=toAddr: (describe(item[0], *item[1]), jump(address_of(item[1][0])))[1]
steps = map(visit_site, enumerate(REVIEW_SITES, 1))
gen = lambda steps=steps: next(steps, None)

# Optional read-only listing of all existing non-default overrides.
show_live_overrides = lambda program: print("\n".join(f"{instruction.getAddress()} {instruction.getFlowOverride()} {instruction}" for instruction in program.getListing().getInstructions(True) if str(instruction.getFlowOverride()) != "NONE"))
