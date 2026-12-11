"""Find potential tail-call overrides without changing the live project."""

from collections import defaultdict, deque
from functools import lru_cache
import json
import struct

from helpers.ghidra.program import IMAGE_BASE, open_program
from helpers.project.paths import artifacts_directory, pegasus_firmware_path


CODE = ((0x400000, 0x439092), (0x43DFC0, 0x43DFD4),
        (0x43E000, 0x43EF20), (0x43FFC0, 0x43FFD4))
EDID = (0x41D07B, 0x41D0FB)
STARTUP = {0x400000, 0x43DFC0, 0x43E01E, 0x43FFC0}
DISPATCH = {0x43E000 + 5 * index for index in range(6)}
SPECIAL = STARTUP | DISPATCH
RETURNS = {"RET", "RETN", "RETF", "IRET", "IRETD"}
MAX_BODY = 1500


def in_code(address):
    return (any(start <= address < end for start, end in CODE)
            and not EDID[0] <= address < EDID[1])


def make_decoder(program, image):
    from ghidra.app.util import PseudoDisassembler
    from ghidra.program.model.lang import UnknownInstructionException
    from ghidra.program.model.mem import MemoryAccessException

    engine = PseudoDisassembler(program)
    space = program.getAddressFactory().getDefaultAddressSpace()

    @lru_cache(maxsize=None)
    def decode(address):
        try:
            instruction = engine.disassemble(space.getAddress(address))
        except (UnknownInstructionException, MemoryAccessException):
            return None
        if instruction is None:
            return None
        flow = instruction.getFlowType()
        size = instruction.getLength()
        if size <= 0 or not in_code(address + size - 1):
            return None
        raw = image[address - IMAGE_BASE:address - IMAGE_BASE + size]
        default_targets = tuple(int(item.getOffset()) for item in instruction.getFlows())
        targets = default_targets
        if raw[0] in (0x9A, 0xEA) and size == 5:
            offset, segment = struct.unpack_from("<HH", raw, 1)
            targets = ((segment << 8) + offset,)
        elif raw[0] in (0xE8, 0xE9, 0xEB) and size in (2, 3):
            relative = int.from_bytes(raw[1:], "little", signed=True)
            targets = (address + size + relative,)
        fall = instruction.getFallThrough()
        return {
            "bytes": raw.hex(" "),
            "text": str(instruction),
            "mnemonic": str(instruction.getMnemonicString()).split(".")[0],
            "call": bool(flow.isCall()),
            "jump": bool(flow.isJump()),
            "conditional": bool(flow.isConditional()),
            "targets": targets,
            "default_targets": default_targets,
            "fall": int(fall.getOffset()) if fall is not None else None,
        }

    return decode


def body_at(entry, entries, decode):
    body = {}
    predecessors = defaultdict(set)
    queue = deque([entry])
    limited = False
    while queue:
        address = queue.popleft()
        if address in body or not in_code(address) or address != entry and address in entries:
            continue
        if len(body) >= MAX_BODY:
            limited = True
            break
        row = decode(address)
        if row is None:
            continue
        body[address] = row
        successors = []
        if row["jump"]:
            successors.extend(row["targets"])
        if row["fall"] is not None:
            successors.append(row["fall"])
        for target in successors:
            predecessors[target].add(address)
            queue.append(target)
    return body, predecessors, limited


def previous_instructions(address, body, predecessors):
    local = []
    visited = set()
    while len(local) < 6 and len(predecessors[address]) == 1 and address not in visited:
        visited.add(address)
        before = next(iter(predecessors[address]))
        row = body[before]
        if row["fall"] != address or row["call"] or row["jump"]:
            break
        local.append({"address": before, "text": row["text"], "bytes": row["bytes"]})
        address = before
    return local[::-1]


def restored_frame(context):
    if not context:
        return False
    for row in reversed(context):
        # Between teardown and the terminal jump, accept only register pops.
        if row["bytes"] in {"c9", "5d"}:
            return True
        if row["text"] not in {"POP AX", "POP CX", "POP DX", "POP BX", "POP SI", "POP DI",
                               "POP DS", "POP ES"}:
            return False
    return False


def return_modes(instructions):
    kinds = {row["mnemonic"] for row in instructions.values()} & RETURNS
    return sorted(kinds)


def calling_mode(row, context):
    if row["mnemonic"] == "CALLF":
        return "far"
    if context and context[-1]["text"] == "PUSH CS":
        return "far"
    return "near"


def frame_start(image, address):
    raw = image[address - IMAGE_BASE:address - IMAGE_BASE + 4]
    if len(raw) == 4 and raw[0] == 0xC8 and raw[3] == 0:
        return "ENTER"
    if raw[:3] in (b"\x55\x8b\xec", b"\x55\x89\xe5"):
        return "PUSH BP; MOV BP,SP"
    return ""


def compatible_mode(source_calls, target_calls, source_returns, target_returns):
    for mode, acceptable in (("far", {"RETF"}), ("near", {"RET", "RETN"})):
        if (source_calls == target_calls == {mode} and target_returns
                and set(target_returns) <= acceptable and set(source_returns) <= acceptable):
            return mode
    return None


def inspect(program, image, names):
    decode = make_decoder(program, image)
    entries = {entry for entry in names if in_code(entry)} | SPECIAL
    calls = defaultdict(set)
    return_types = {}
    jump_rows = defaultdict(list)
    limited_count = 0
    for entry in sorted(entries):
        body, predecessors, limited = body_at(entry, entries, decode)
        limited_count += limited
        return_types[entry] = return_modes(body)
        for address, row in body.items():
            if len(row["targets"]) != 1 or row["targets"][0] not in entries:
                continue
            target = row["targets"][0]
            if row["call"]:
                context = previous_instructions(address, body, predecessors)
                calls[target].add((address, calling_mode(row, context)))
            elif row["jump"] and not row["conditional"] and target != entry:
                context = previous_instructions(address, body, predecessors)
                jump_rows[address].append({
                    "entry": entry,
                    "target": target,
                    "context": context,
                    "teardown": restored_frame(context),
                    "limited": limited,
                })

    rows = []
    for address, owners in sorted(jump_rows.items()):
        owner = owners[0]
        entry, target = owner["entry"], owner["target"]
        insn = decode(address)
        source_modes = {mode for _, mode in calls[entry]}
        target_modes = {mode for _, mode in calls[target]}
        convention = compatible_mode(source_modes, target_modes, return_types[entry], return_types[target])
        frame = frame_start(image, entry)
        reasons = []
        if any(item["entry"] in SPECIAL for item in owners) or target in SPECIAL:
            reasons.append("startup or boot dispatch")
        if len(owners) > 1:
            reasons.append("multiple decoded source bodies")
        if insn["default_targets"] != insn["targets"]:
            reasons.append("decoder and raw target disagree")
        if not frame or not owner["teardown"]:
            reasons.append("source frame teardown unverified at the jump")
        if not convention:
            reasons.append("source and destination call/return conventions not corroborated")
        if insn["mnemonic"] == "JMPF" and convention != "far":
            reasons.append("far jump without a corroborated far-return convention")
        if owner["limited"]:
            reasons.append("source traversal reached its instruction cap")
        rows.append({
            "address": address, "bytes": insn["bytes"], "instruction": insn["text"],
            "source_entry": entry, "source_name": names.get(entry, ""), "owners": owners,
            "target": target, "target_name": names.get(target, ""), "source_frame": frame,
            "source_calls": sorted(calls[entry]), "target_calls": sorted(calls[target]),
            "source_returns": return_types[entry], "target_returns": return_types[target],
            "convention": convention, "hold_reasons": reasons,
            "proposal": "" if reasons else "CALL_RETURN",
        })
    return {"function_entries_walked": len(entries), "instruction_cap_hits": limited_count, "rows": rows}


def main():
    artifacts = artifacts_directory()
    snapshot = json.loads((artifacts / "ghidra_functions.json").read_text(encoding="utf-8"))
    names = {int(item["address"], 16): item["name"] for item in snapshot["items"]}
    image = pegasus_firmware_path().read_bytes()
    with open_program() as program:
        report = inspect(program, image, names)
    report["image_sha256"] = snapshot["sha256"]
    output = artifacts / "flow_inventory.json"
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    proposals = sum(bool(row["proposal"]) for row in report["rows"])
    print(f"Walked {report['function_entries_walked']} entries. "
          f"Found {len(report['rows'])} cross-entry jumps, {proposals} proposed overrides.")


if __name__ == "__main__":
    main()
