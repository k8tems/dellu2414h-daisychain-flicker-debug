#@runtime PyGhidra
"""Create the seven call-backed functions in the active 0.41 program."""

from collections import deque

# Entry bytes, body upper bound (exclusive), and exact far-return epilogue.
CANDIDATES = (
    (0x40FC0E, "c8 28 00 00", 0x41031B, 0x410319, "c9 cb"),
    (0xFF0ABA, "55 8b ec", 0xFF0AC9, 0xFF0AC7, "5d cb"),
    (0xFF0C2A, "55 8b ec", 0xFF0C7F, 0xFF0C7D, "5d cb"),
    (0xFF0CC4, "c8 02 00 00", 0xFF0D17, 0xFF0D15, "c9 cb"),
    (0xFF1026, "c8 02 00 00", 0xFF10AC, 0xFF10AA, "c9 cb"),
    (0xFF388F, "c8 08 00 00", 0xFF38F9, 0xFF38F7, "c9 cb"),
    (0xFF5EF9, "55 8b ec", 0xFF5F0D, 0xFF5F0B, "5d cb"),
)
FLASH_CALL = 0x411F39
FLASH_TARGET = 0x40FC0E
WRONG_FLASH_TARGET = 0x41FC0E
PROGRAM_PATH = "/Pegasus Splitter App 0.41"
APPLICATION_SHA256 = "3ef10551ba65d2f060e6bd3592276b1510cf98638ff63b5295151072bdc969d6"


def verify_bytes(memory, address, expected_hex):
    from jpype.types import JArray, JByte

    expected = bytes.fromhex(expected_hex)
    actual = JArray(JByte)(len(expected))
    if memory.getBytes(address, actual) != len(expected) or bytes(actual) != expected:
        raise ValueError(f"Bytes at {address} differ from the experiment.")


def bounded_body(program, entry, bounds, monitor):
    from ghidra.app.cmd.disassemble import DisassembleCommand
    from ghidra.program.model.address import AddressSet

    listing = program.getListing()
    body = AddressSet()
    pending = deque([entry])
    visited = set()
    stopped = set()
    while pending:
        monitor.checkCancelled()
        current = pending.popleft()
        if current in visited:
            continue
        visited.add(current)
        if not bounds.contains(current):
            stopped.add(f"{current}: outside bounds")
            continue

        instruction = listing.getInstructionAt(current)
        if instruction is None:
            # A recursive disassembly started at an existing instruction can
            # leave its undefined successors untouched.
            if (
                listing.getDefinedDataContaining(current) is not None
                or listing.getInstructionContaining(current) is not None
            ):
                stopped.add(f"{current}: existing data or mid-instruction")
                continue
            command = DisassembleCommand(current, bounds, False)
            command.enableCodeAnalysis(False)
            command.applyTo(program, monitor)
            instruction = listing.getInstructionAt(current)
            if instruction is None:
                stopped.add(f"{current}: {command.getStatusMsg() or 'could not decode'}")
                continue
        end = instruction.getMaxAddress()
        if not bounds.contains(end) or body.intersects(current, end):
            stopped.add(f"{current}: instruction crosses a decoded boundary")
            continue
        body.addRange(current, end)

        flow = instruction.getFlowType()
        if flow.isJump():
            pending.extend(instruction.getFlows())
        fallthrough = instruction.getFallThrough()
        if fallthrough is not None:
            pending.append(fallthrough)
        elif flow.isCall():
            stopped.add(f"{current}: call has no fallthrough")
    return body, sorted(stopped)


def ensure_function(program, address, candidate, monitor):
    from ghidra.program.model.address import AddressSet
    from ghidra.program.model.symbol import SourceType

    start, prologue, end, epilogue, ending_bytes = candidate
    entry = address(start)
    ret = address(epilogue + 1)
    listing = program.getListing()
    manager = program.getFunctionManager()
    verify_bytes(program.getMemory(), entry, prologue)
    verify_bytes(program.getMemory(), address(epilogue), ending_bytes)

    existing = manager.getFunctionAt(entry)
    if existing is not None:
        if not existing.getBody().contains(ret):
            raise ValueError(f"Existing function at {entry} does not contain its verified return.")
        return False

    owner = manager.getFunctionContaining(entry)
    if owner is not None:
        raise ValueError(f"Entry {entry} is already owned by {owner.getName()}.")
    instruction = listing.getInstructionContaining(entry)
    if listing.getDefinedDataContaining(entry) is not None or (
        instruction is not None and instruction.getAddress() != entry
    ):
        raise ValueError(f"Entry {entry} overlaps existing data or an instruction.")

    bounds = AddressSet(entry, address(end - 1))
    body, stopped = bounded_body(program, entry, bounds, monitor)
    teardown = listing.getInstructionAt(address(epilogue))
    return_instruction = listing.getInstructionAt(ret)
    if (
        not body.contains(entry) or not body.contains(address(epilogue)) or not body.contains(ret)
        or teardown is None or teardown.getFallThrough() != ret
        or return_instruction is None or str(return_instruction.getMnemonicString()) != "RETF"
    ):
        detail = "; ".join(stopped[:12]) or "no blocked decoding paths"
        raise ValueError(
            f"Bounded walk from {entry} did not reach the epilogue at {address(epilogue)} "
            f"and far return at {ret}. Stopped paths: {detail}."
        )
    overlaps = manager.getFunctionsOverlapping(body)
    if overlaps.hasNext():
        overlap = overlaps.next()
        raise ValueError(f"Body at {entry} overlaps {overlap.getName()} at {overlap.getEntryPoint()}.")
    if manager.createFunction(None, entry, body, SourceType.DEFAULT) is None:
        raise RuntimeError(f"Ghidra could not create the function at {entry}.")
    return True


def correct_flash_call(program, address, monitor):
    from ghidra.app.cmd.disassemble import DisassembleCommand
    from ghidra.program.model.address import AddressSet
    from ghidra.program.model.pcode import PcodeOp
    from ghidra.program.model.symbol import RefType, SourceType

    site = address(FLASH_CALL)
    target = address(FLASH_TARGET)
    wrong_target = address(WRONG_FLASH_TARGET)
    listing = program.getListing()
    verify_bytes(program.getMemory(), address(FLASH_CALL - 1), "0e e8 d2 dc")
    if listing.getInstructionAt(site) is None:
        command = DisassembleCommand(site, AddressSet(site, address(FLASH_CALL + 2)), False)
        command.enableCodeAnalysis(False)
        command.applyTo(program, monitor)
    instruction = listing.getInstructionAt(site)
    if instruction is None or not instruction.getFlowType().isCall() or instruction.getLength() != 3:
        raise ValueError(f"Expected a three-byte call at {site}.")

    references = program.getReferenceManager()
    for ref in references.getReferencesFrom(site):
        if not ref.getReferenceType().isCall():
            continue
        dest = ref.getToAddress()
        if dest == wrong_target and ref.getSource() in (SourceType.DEFAULT, SourceType.ANALYSIS):
            references.delete(ref)
        elif dest != target:
            raise ValueError(f"Unexpected call reference at {site} to {dest}.")
    override = references.addMemoryReference(
        site, target, RefType.CALL_OVERRIDE_UNCONDITIONAL, SourceType.USER_DEFINED, 0
    )
    references.setPrimary(override, True)
    call_targets = [
        op.getInput(0).getAddress()
        for op in instruction.getPcode(True)
        if op.getOpcode() == PcodeOp.CALL
    ]
    if not override.isPrimary() or call_targets != [target]:
        raise RuntimeError(f"Could not apply the call target at {site}.")


def apply_call_backed_functions(program, monitor):
    if (
        str(program.getDomainFile().getPathname()) != PROGRAM_PATH
        or str(program.getLanguageID()) != "x86:LE:16:Turbo186"
        or program.getExecutableSHA256() != APPLICATION_SHA256
    ):
        raise ValueError("Open /Pegasus Splitter App 0.41 with the verified Turbo186 import.")

    address = program.getAddressFactory().getDefaultAddressSpace().getAddress
    transaction = program.startTransaction("Apply call-backed Pegasus 0.41 functions")
    committed = False
    created = 0
    try:
        for candidate in CANDIDATES:
            monitor.checkCancelled()
            created += ensure_function(program, address, candidate, monitor)
        correct_flash_call(program, address, monitor)
        committed = True
    finally:
        program.endTransaction(transaction, committed)
    print(
        f"Created {created} functions, {len(CANDIDATES) - created} already present. "
        "Verified the call override at 0x411F39 to 0x40FC0E."
    )


if "currentProgram" in globals():
    from ghidra.util.task import TaskMonitor

    apply_call_backed_functions(currentProgram, globals().get("monitor") or TaskMonitor.DUMMY)
