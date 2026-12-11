#@runtime PyGhidra

from ghidra.program.model.listing import FlowOverride
from ghidra.program.model.mem import MemoryAccessException


CALL_BYTES = bytes.fromhex("9a 63 00 00 ff")


def cleanup_after(program, instruction):
    address = instruction.getMaxAddress().add(1)
    memory = program.getMemory()
    try:
        prefix = bytes(int(memory.getByte(address.add(i))) & 0xff for i in range(3))
        if prefix[:2] == b"\x83\xc4":
            amount = prefix[2]
        elif prefix[:2] == b"\x81\xc4":
            amount = prefix[2] | ((int(memory.getByte(address.add(3))) & 0xff) << 8)
        else:
            return None
    except MemoryAccessException:
        return None
    return amount if 0 < amount <= 0x7e and amount % 2 == 0 else None


def show_call_terminators(program, monitor):
    listing = program.getListing()
    count = 0
    for instruction in listing.getInstructions(True):
        monitor.checkCancelled()
        if (instruction.getFlowOverride() != FlowOverride.CALL_RETURN
                or str(instruction.getMnemonicString()) not in ("CALL", "CALLF")):
            continue
        count += 1
        cleanup = cleanup_after(program, instruction)
        after = instruction.getMaxAddress().add(1)
        decoded = listing.getInstructionAt(after) is not None
        raw = bytes(int(value) & 0xff for value in instruction.getBytes())
        target = "FF00:0063" if raw == CALL_BYTES else str(instruction)
        tail = f"ADD SP,{cleanup:#x}" if cleanup is not None else "cleanup unverified"
        print(f"{instruction.getAddress()} {target} | {after} {tail} | "
              f"{'instruction present' if decoded else 'no defined instruction'}")
    print(f"{count} actual CALL/CALLF instructions with CALL_RETURN.")


if __name__ == "__main__":
    show_call_terminators(currentProgram, monitor)
