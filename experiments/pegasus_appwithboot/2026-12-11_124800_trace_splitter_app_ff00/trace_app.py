"""Trace the Pegasus Splitter App startup to first FF00 transfers."""

from collections import deque
import json
import re
import struct
from time import perf_counter

from helpers.ghidra.program import IMAGE_BASE, open_program
from helpers.project.paths import artifacts_directory, pegasus_firmware_path


ENTRY = 0x43DFC0
APP_RANGES = ((0x400000, 0x439092), (0x43DFC0, 0x43DFD4))
MAX_CALL_DEPTH = 24
MAX_STATES = 100_000
FAR_FF00 = re.compile(rb"(?=([\x9a\xea]..\x00\xff))", re.DOTALL)


def app_address(address):
    return any(start <= address < end for start, end in APP_RANGES)


def decode(disassembler, space, pc, image):
    insn = disassembler.disassemble(space.getAddress(pc))
    flow = insn.getFlowType()
    mnemonic = str(insn.getMnemonicString())
    size = insn.getLength()
    raw = image[pc - IMAGE_BASE:pc - IMAGE_BASE + size]
    targets = [int(addr.getOffset()) for addr in insn.getFlows()]
    far_segment = None
    if raw[0] in (0x9A, 0xEA) and size == 5:
        offset, far_segment = struct.unpack_from("<HH", raw, 1)
        targets = [(far_segment << 8) + offset]
    pcode = [str(op.getMnemonic()) for op in insn.getPcode()]
    return {
        "address": pc,
        "bytes": raw.hex(" "),
        "mnemonic": mnemonic,
        "text": str(insn),
        "size": size,
        "targets": targets,
        "fallthrough": int(insn.getFallThrough().getOffset()) if insn.hasFallthrough() else None,
        "is_call": bool(flow.isCall()),
        "is_jump": bool(flow.isJump()),
        "is_conditional": bool(flow.isConditional()),
        "is_computed": bool(flow.isComputed()),
        "is_return": mnemonic.split(".")[0] in {"RET", "RETF", "RETN", "IRET"},
        "far_segment": far_segment,
        "pcode_store_count": pcode.count("STORE"),
    }


def path_to(state, parents):
    path = []
    while state is not None:
        path.append(state[0])
        state = parents[state]
    return path[::-1]


def trace(program, image):
    from ghidra.app.util import PseudoDisassembler
    from ghidra.program.model.lang import UnknownInstructionException
    from ghidra.program.model.mem import MemoryAccessException

    space = program.getAddressFactory().getDefaultAddressSpace()
    disassembler = PseudoDisassembler(program)
    initial = (ENTRY, ())
    parents = {initial: None}
    queue = deque([initial])
    decoded = {}
    stops = {}
    edges = set()
    state_limit_reached = False
    while queue:
        state = queue.popleft()
        pc, stack = state
        reason = None
        target = None
        next_states = []
        if not app_address(pc):
            reason = "outside_application"
        else:
            try:
                if pc not in decoded:
                    decoded[pc] = decode(disassembler, space, pc, image)
            except (UnknownInstructionException, MemoryAccessException):
                reason = "decode_failure"
        if reason is None:
            row = decoded[pc]
            targets = row["targets"]
            fall = row["fallthrough"]
            if row["far_segment"] == 0xFF00:
                reason, target = "direct_ff00", targets[0]
            elif row["is_return"]:
                if stack and not row["mnemonic"].startswith("IRET"):
                    next_states.append((stack[-1], stack[:-1]))
                else:
                    reason = "return_without_matching_call"
            elif row["is_call"]:
                if not targets:
                    reason = "unresolved_call"
                elif len(stack) >= MAX_CALL_DEPTH or fall is None:
                    reason = "call_limit_or_missing_return_address"
                else:
                    next_states.extend((addr, stack + (fall,)) for addr in targets)
            elif row["is_jump"]:
                if not targets:
                    reason = "unresolved_jump"
                next_states.extend((addr, stack) for addr in targets)
                if row["is_conditional"] and fall is not None:
                    next_states.append((fall, stack))
            elif fall is not None:
                next_states.append((fall, stack))
            else:
                reason = "terminal_instruction"
        if reason is not None and (pc, reason) not in stops:
            path = path_to(state, parents)
            stops[(pc, reason)] = {
                "address": pc,
                "reason": reason,
                "target": target,
                "instructions_before_stop": len(path) - 1,
                "path": path,
            }
        for next_state in next_states:
            edges.add((pc, next_state[0]))
            if next_state not in parents:
                if len(parents) >= MAX_STATES:
                    state_limit_reached = True
                else:
                    parents[next_state] = state
                    queue.append(next_state)
    return {
        "entry": ENTRY,
        "app_ranges": APP_RANGES,
        "state_count": len(parents),
        "state_limit_reached": state_limit_reached,
        "max_call_depth": MAX_CALL_DEPTH,
        "decoded": list(decoded.values()),
        "edges": sorted(edges),
        "stops": list(stops.values()),
    }


def main():
    start = perf_counter()
    image = pegasus_firmware_path().read_bytes()
    with open_program() as program:
        trace_start = perf_counter()
        result = trace(program, image)
        result["traversal_seconds"] = round(perf_counter() - trace_start, 6)
    result["raw_direct_ff00_candidates"] = [
        {
            "address": IMAGE_BASE + match.start(),
            "bytes": match[1].hex(" "),
            "target": 0xFF0000 + int.from_bytes(match[1][1:3], "little"),
            "in_app_ranges": app_address(IMAGE_BASE + match.start()),
        }
        for match in FAR_FF00.finditer(image)
    ]
    result["analysis_wall_seconds"] = round(perf_counter() - start, 6)
    output = artifacts_directory() / "application_trace.json"
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {output.name} with {result['state_count']} states")


if __name__ == "__main__":
    main()
