#@runtime PyGhidra

from collections import Counter

from ghidra.app.cmd.disassemble import DisassembleCommand
from ghidra.app.util import PseudoDisassembler
from ghidra.program.model.lang import UnknownInstructionException
from ghidra.program.model.address import AddressSet
from ghidra.program.model.listing import FlowOverride
from ghidra.program.model.mem import MemoryAccessException


CALL_BYTES = bytes.fromhex("9a 63 00 00 ff")
EXPECTED_TARGET = 0xFF0063
BODY_INSTRUCTION_LIMIT = 24
# Address and exact bytes of the following ADD SP, imm instruction.
CANDIDATES = (
    (0x400746, "83 c4 06"),
    (0x400F70, "83 c4 06"),
    (0x400FF5, "83 c4 06"),
    (0x40260C, "83 c4 06"),
    (0x40262C, "83 c4 06"),
    (0x40264E, "83 c4 06"),
    (0x402667, "83 c4 06"),
    (0x4026D1, "83 c4 06"),
    (0x40270F, "83 c4 06"),
    (0x404A66, "83 c4 06"),
    (0x404AF0, "83 c4 06"),
    (0x405CF2, "83 c4 06"),
    (0x406648, "83 c4 06"),
    (0x4066EA, "83 c4 06"),
    (0x4067D8, "83 c4 08"),
    (0x406849, "83 c4 06"),
    (0x4069DD, "83 c4 06"),
    (0x407257, "83 c4 06"),
    (0x40726D, "83 c4 06"),
    (0x40729E, "83 c4 06"),
    (0x4072F1, "83 c4 06"),
    (0x407325, "83 c4 06"),
    (0x407381, "83 c4 06"),
    (0x407431, "83 c4 06"),
    (0x407531, "83 c4 06"),
    (0x40759C, "83 c4 06"),
    (0x4075CE, "83 c4 06"),
    (0x4076AF, "83 c4 06"),
    (0x4076D9, "83 c4 06"),
    (0x407713, "83 c4 08"),
    (0x40775B, "83 c4 08"),
    (0x40776B, "83 c4 08"),
    (0x407854, "83 c4 06"),
    (0x407895, "83 c4 04"),
    (0x407DA7, "83 c4 0c"),
    (0x407DE2, "83 c4 0c"),
    (0x407E0F, "83 c4 06"),
    (0x407F59, "83 c4 06"),
    (0x407F90, "83 c4 0a"),
    (0x4082E9, "83 c4 06"),
    (0x408318, "83 c4 06"),
    (0x4083B6, "83 c4 08"),
    (0x4083F7, "83 c4 08"),
    (0x408534, "83 c4 06"),
    (0x4086A1, "83 c4 0a"),
    (0x408742, "83 c4 06"),
    (0x4087DF, "83 c4 06"),
    (0x408990, "83 c4 06"),
    (0x409000, "83 c4 06"),
    (0x40AA3A, "83 c4 06"),
    (0x40B1F3, "83 c4 06"),
    (0x40B3E9, "83 c4 06"),
    (0x40B48F, "83 c4 06"),
    (0x40B4EE, "83 c4 06"),
    (0x40C25E, "83 c4 06"),
    (0x40C294, "83 c4 06"),
    (0x414B4F, "83 c4 06"),
    (0x414BB7, "83 c4 06"),
    (0x41A78D, "83 c4 06"),
    (0x41A7B8, "83 c4 06"),
    (0x41A8AA, "83 c4 06"),
    (0x41BD2C, "83 c4 06"),
    (0x41D255, "83 c4 06"),
    (0x41DBEF, "83 c4 06"),
    (0x41DBFE, "83 c4 06"),
    (0x41DC89, "83 c4 06"),
    (0x41DC96, "83 c4 06"),
    (0x41DCC0, "83 c4 06"),
    (0x41DCCF, "83 c4 06"),
    (0x41E0B4, "83 c4 06"),
    (0x41E15D, "83 c4 06"),
    (0x41FB31, "83 c4 06"),
    (0x41FB55, "83 c4 06"),
    (0x420538, "83 c4 06"),
    (0x425C83, "83 c4 06"),
    (0x4297C8, "83 c4 06"),
    (0x429DD8, "83 c4 08"),
    (0x433DCF, "83 c4 06"),
    (0x4342A4, "83 c4 06"),
    (0x4383D8, "83 c4 06"),
    (0x43E18E, "83 c4 06"),
    (0x43E27D, "83 c4 06"),
    (0x43E799, "83 c4 06"),
    (0x43EF08, "83 c4 04"),
)


def continuation_limit(program, decoder, start, owner):
    listing = program.getListing()
    functions = program.getFunctionManager()
    address = start
    last = None
    for _ in range(BODY_INSTRUCTION_LIMIT):
        existing_owner = functions.getFunctionContaining(address)
        if existing_owner is not None and existing_owner != owner:
            break
        if listing.getDefinedDataContaining(address) is not None:
            break
        existing = listing.getInstructionContaining(address)
        if existing is not None and existing.getAddress() != address:
            break
        try:
            instruction = decoder.disassemble(address)
        except (UnknownInstructionException, MemoryAccessException):
            break
        if instruction is None:
            break
        last = address.add(instruction.getLength() - 1)
        flow = instruction.getFlowType()
        fall = instruction.getFallThrough()
        if flow.isCall() or flow.isJump() or fall is None:
            break
        address = fall
    return last


def restore_one(program, monitor, decoder, site, cleanup_hex):
    listing = program.getListing()
    space = program.getImageBase().getAddressSpace()
    address = space.getAddress(site)
    instruction = listing.getInstructionAt(address)
    if instruction is None:
        return "skipped", "no live instruction at the callsite"
    if bytes(int(value) & 0xff for value in instruction.getBytes()) != CALL_BYTES:
        return "skipped", "call bytes changed"
    if tuple(instruction.getDefaultFlows()) != (space.getAddress(EXPECTED_TARGET),):
        return "skipped", "default call target changed"

    override = instruction.getFlowOverride()
    if override == FlowOverride.NONE:
        return "already default", "no flow override set"
    if override != FlowOverride.CALL_RETURN or instruction.isFallThroughOverridden():
        return "skipped", f"preserving {override} or explicit fall-through settings"

    continuation = address.add(len(CALL_BYTES))
    cleanup = bytes.fromhex(cleanup_hex)
    memory = program.getMemory()
    try:
        actual = bytes(int(memory.getByte(continuation.add(i))) & 0xff for i in range(len(cleanup)))
    except MemoryAccessException:
        return "skipped", "caller cleanup bytes are unavailable"
    if actual != cleanup:
        return "skipped", f"caller cleanup changed ({actual.hex(' ')})"

    owner = program.getFunctionManager().getFunctionContaining(address)
    end = continuation_limit(program, decoder, continuation, owner)
    if end is None or end.subtract(continuation) + 1 < len(cleanup):
        return "skipped", "could not verify the first continuation instruction"

    instruction.setFlowOverride(FlowOverride.NONE)
    if listing.getInstructionAt(continuation) is None:
        command = DisassembleCommand(continuation, AddressSet(continuation, end), True)
        command.enableCodeAnalysis(False)
        command.applyTo(program, monitor)
    if listing.getInstructionAt(continuation) is None:
        # Leave the original override in place when the continuation cannot be added.
        instruction.setFlowOverride(FlowOverride.CALL_RETURN)
        return "skipped", "continuation could not be disassembled"
    return "restored", f"continuation at {continuation}"


def apply_call_continuations(program, monitor):
    counts = Counter()
    decoder = PseudoDisassembler(program)
    transaction = program.startTransaction("Restore returning Pegasus calls")
    commit = False
    try:
        for site, cleanup_hex in CANDIDATES:
            monitor.checkCancelled()
            result, detail = restore_one(program, monitor, decoder, site, cleanup_hex)
            counts[result] += 1
            print(f"{site:#08x}: {result} ({detail})")
        commit = True
    finally:
        program.endTransaction(transaction, commit)

    print(f"Restored {counts['restored']}, already default {counts['already default']}, "
          f"skipped {counts['skipped']}.")
    return counts


if __name__ == "__main__":
    apply_call_continuations(currentProgram, monitor)
