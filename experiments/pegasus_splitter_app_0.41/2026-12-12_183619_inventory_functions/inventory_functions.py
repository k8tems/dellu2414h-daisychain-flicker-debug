"""Build a reviewable function inventory from raw Pegasus code and live names."""

from collections import Counter, defaultdict, deque
import csv
from functools import lru_cache
import json
import re
import struct
from time import perf_counter

from helpers.ghidra.program import LANGUAGE, open_program
from helpers.project.paths import EXPECTED_INPUTS, artifacts_directory, memory_inputs


CODE_RANGES = (
    ("application", 0x400000, 0x42F186),
    ("application_handoff", 0x43FFC0, 0x43FFD4),
    ("irom_jump_table", 0xFF0000, 0xFF00BA),
    ("irom_code_and_data", 0xFF00BB, 0xFF863A),
    ("irom_startup_jump", 0xFFFFE0, 0xFFFFE5),
)
DATA_RANGES = ((0xFF04A9, 0xFF04CF),)  # IROM version and build timestamp
ROOTS = {
    0x400000: "application_start",
    0x43FFC0: "application_handoff",
    0xFF00BB: "irom_startup",
    0xFFFFE0: "irom_startup_jump",
}
RETURN_TYPES = {"RET", "RETN", "RETF", "IRET", "IRETD"}
PATTERN = re.compile(rb"(?=(\xc8..\x00|\x55(?:\x8b\xec|\x89\xe5)))", re.DOTALL)
MAX_BODY_INSTRUCTIONS = 1500


def region(address):
    if any(start <= address < end for start, end in DATA_RANGES):
        return None
    return next((name for name, start, end in CODE_RANGES if start <= address < end), None)


def captured_bytes(images, address, size):
    for base, image in images.items():
        if base <= address < base + len(image):
            return image[address - base:address - base + size]
    return b""


def mapped_entries(images):
    roles = defaultdict(set, {address: {name} for address, name in ROOTS.items()})
    for address in range(0xFF0000, 0xFF00BA, 3):
        opcode, displacement = struct.unpack("<Bh", captured_bytes(images, address, 3))
        if opcode != 0xE9:
            raise ValueError(f"Expected an IROM dispatch jump at {address:#x}")
        target = 0xFF0000 + ((address + 3 + displacement) & 0xFFFF)
        if region(target) != "irom_code_and_data":
            raise ValueError(f"IROM dispatch target outside its code region: {target:#x}")
        roles[address].add("IROM jump-table slot")
        roles[target].add("IROM jump-table target")
    for slot, (offset, segment) in enumerate(struct.iter_unpack("<HH", images[0][:0x80])):
        target = (segment << 8) + offset
        if region(target):
            roles[target].add(f"low-memory vector slot {slot:#04x}")
    return {address: " | ".join(sorted(names)) for address, names in roles.items()}


def prologue(images, address):
    raw = captured_bytes(images, address, 4)
    code_region = region(address)
    if not code_region:
        return ""
    if len(raw) == 4 and raw[0] == 0xC8 and raw[3] == 0 and region(address + 3) == code_region:
        return "ENTER (level 0)"
    if raw[:3] in (b"\x55\x8b\xec", b"\x55\x89\xe5") and region(address + 2) == code_region:
        return "PUSH BP; MOV BP,SP"
    return ""


def make_decoder(program, images):
    from ghidra.app.util import PseudoDisassembler
    from ghidra.program.model.lang import UnknownInstructionException
    from ghidra.program.model.mem import MemoryAccessException

    engine = PseudoDisassembler(program)
    space = program.getAddressFactory().getDefaultAddressSpace()

    @lru_cache(maxsize=None)
    def decode(address):
        try:
            insn = engine.disassemble(space.getAddress(address))
            if insn is None:
                return None
            flow = insn.getFlowType()
            size = insn.getLength()
            if size <= 0 or region(address + size - 1) != region(address):
                return None
            targets = tuple(int(item.getOffset()) for item in insn.getFlows())
            raw = captured_bytes(images, address, size)
            if raw[0] in (0x9A, 0xEA) and size == 5:
                off, seg = struct.unpack_from("<HH", raw, 1)
                targets = ((seg << 8) + off,)
            elif region(address) == "irom_jump_table" and raw[0] == 0xE9 and size == 3:
                displacement, = struct.unpack_from("<h", raw, 1)
                targets = (0xFF0000 + ((address + 3 + displacement) & 0xFFFF),)
            mnemonic = str(insn.getMnemonicString()).split(".")[0]
            fall = int(insn.getFallThrough().getOffset()) if insn.hasFallthrough() else None
            pop_bp = raw == b"\x5d"
            return size, mnemonic, targets, fall, bool(flow.isCall()), bool(flow.isJump()), pop_bp
        except (UnknownInstructionException, MemoryAccessException):
            return None

    return decode


def walk_body(entry, boundaries, decode):
    queue = deque([entry])
    body = {}
    calls = set()
    tail_or_boundary = set()
    direct_jump_boundaries = set()
    indirect_calls = set()
    other_exits = set()
    while queue:
        address = queue.popleft()
        if address in body:
            continue
        if address != entry and address in boundaries:
            tail_or_boundary.add(address)
            continue
        if not region(address):
            other_exits.add((address, "outside code ranges"))
            continue
        if len(body) >= MAX_BODY_INSTRUCTIONS:
            other_exits.add((address, "instruction limit"))
            break
        instruction = decode(address)
        if instruction is None:
            other_exits.add((address, "decode failed"))
            continue
        body[address] = instruction
        _, mnemonic, targets, fall, is_call, is_jump, _ = instruction
        if mnemonic in RETURN_TYPES:
            continue
        if is_call:
            if targets:
                calls.update((address, target) for target in targets)
            else:
                indirect_calls.add(address)
        elif is_jump:
            if targets:
                queue.extend(targets)
                if fall is None:
                    direct_jump_boundaries.update(
                        target for target in targets if target != entry and target in boundaries
                    )
            else:
                other_exits.add((address, "unresolved jump"))
        elif fall is None:
            other_exits.add((address, mnemonic))
        if fall is not None:
            queue.append(fall)
    predecessors = defaultdict(list)
    for address, (_, mnemonic, targets, fall, _, is_jump, pop_bp) in body.items():
        if fall is not None:
            teardown = "POP BP" if pop_bp else mnemonic if mnemonic == "LEAVE" else ""
            predecessors[fall].append(teardown)
        if is_jump:
            for target in targets:
                predecessors[target].append("")
    returns = [
        (address, insn[1], sorted({item for item in predecessors[address] if item}))
        for address, insn in sorted(body.items())
        if insn[1] in RETURN_TYPES
    ]
    return {
        "body": body,
        "calls": calls,
        "returns": returns,
        "indirect_calls": sorted(indirect_calls),
        "boundary_targets": sorted(tail_or_boundary),
        "direct_jump_boundaries": direct_jump_boundaries,
        "other_exits": sorted(other_exits),
    }


def direct_targets(seeds, boundaries, decode, follow_jump_boundaries=False):
    scanned = set()
    targets = set()
    callers = defaultdict(set)
    queue = deque(sorted(seeds))
    while queue:
        entry = queue.popleft()
        if entry in scanned:
            continue
        scanned.add(entry)
        facts = walk_body(entry, boundaries, decode)
        if follow_jump_boundaries:
            queue.extend(sorted(facts["direct_jump_boundaries"] - scanned))
        for site, target in facts["calls"]:
            if region(target):
                callers[target].add((entry, site))
                targets.add(target)
                if target not in scanned:
                    queue.append(target)
    return targets, callers


def discover(program, images, listed):
    decode = make_decoder(program, images)
    roles = mapped_entries(images)
    raw_patterns = {
        start + match.start()
        for _, start, end in CODE_RANGES
        for match in PATTERN.finditer(captured_bytes(images, start, end - start))
        if prologue(images, start + match.start())
    }
    known = {address for address in (set(listed) | set(roles)) if region(address)}
    # Preserve the live entry boundaries while expanding calls. A forward
    # call's fallthrough is explored independently of the callee.
    first_targets, _ = direct_targets(known, known, decode)
    boundaries = known | first_targets
    seed_targets, all_callers = direct_targets(boundaries, boundaries, decode)
    boundaries |= seed_targets
    final_targets, all_callers = direct_targets(boundaries, boundaries, decode)
    boundaries |= final_targets
    anchored_targets, _ = direct_targets(ROOTS, boundaries, decode, follow_jump_boundaries=True)
    rows = []
    interior = defaultdict(set)
    starts_reached = defaultdict(set)
    established = boundaries | set(ROOTS)
    evidence = {}
    for address in sorted(established):
        facts = walk_body(address, boundaries, decode)
        body = facts.pop("body")
        facts["body_instruction_count"] = len(body)
        facts["max_decoded_address_exclusive"] = max(
            (pc + insn[0] for pc, insn in body.items()), default=None
        )
        evidence[address] = facts
        for instruction, (size, *_) in body.items():
            starts_reached[instruction].add(address)
            for inner in range(instruction + 1, instruction + size):
                interior[inner].add(address)

    for address in sorted(set(listed) | boundaries | raw_patterns):
        frame = prologue(images, address)
        flags = []
        facts = evidence.get(address, {})
        if not region(address):
            flags.append("outside known code or inside confirmed data")
            raw = captured_bytes(images, address, 16)
            if len(raw) == 16 and (raw == b"\xff" * 16 or raw == b"\0" * 16):
                flags.append("uniform fill")
        elif interior[address]:
            flags.append("inside a decoded instruction from another entry")
        else:
            if not facts:
                facts = walk_body(address, boundaries, decode)
                body = facts.pop("body")
                facts["body_instruction_count"] = len(body)
                facts["max_decoded_address_exclusive"] = max(
                    (pc + insn[0] for pc, insn in body.items()), default=None
                )
            if starts_reached[address] - {address}:
                flags.append("also reached inside another body")
        returns = facts.get("returns", [])
        if not region(address) or interior[address]:
            support = "conflicting entry or byte match"
        elif address in roles:
            support = "startup, dispatch, or vector entry"
        elif address in anchored_targets:
            support = "direct call from startup-rooted code"
        elif address in all_callers:
            support = "direct call from decoded code"
        elif address in listed:
            support = "Ghidra listing entry"
        elif returns:
            support = "prologue and reachable return"
        else:
            support = "prologue without a verified return"
        frame_far_return = bool(frame and any(kind == "RETF" for _, kind, _ in returns))
        rows.append({
            "address": address,
            "region": region(address) or "outside code map",
            "ghidra_name": listed.get(address, ""),
            "entry_support": support,
            "known_role": roles.get(address, ""),
            "prologue": frame,
            "returns": returns,
            "frame_and_far_return": frame_far_return,
            "matching_epilogue": bool(frame and any(
                kind == "RETF" and ("LEAVE" if frame.startswith("ENTER") else "POP BP") in teardown
                for _, kind, teardown in returns
            )),
            "callers": sorted(all_callers[address]),
            "startup_rooted_call_target": address in anchored_targets,
            "body_instruction_count": facts.get("body_instruction_count", 0),
            "max_decoded_address_exclusive": facts.get("max_decoded_address_exclusive"),
            "boundary_targets": facts.get("boundary_targets", []),
            "indirect_calls": facts.get("indirect_calls", []),
            "other_exits": facts.get("other_exits", []),
            "overlapping_instruction_owners": sorted(interior[address]),
            "overlapping_body_owners": sorted(starts_reached[address] - {address}),
            "flags": flags,
        })
    return rows


def coverage(rows):
    return {
        "entries": len(rows),
        "prologue_counts": dict(Counter(row["prologue"] or "(other)" for row in rows)),
        "frame_and_reachable_retf": sum(row["frame_and_far_return"] for row in rows),
        "exact_frame_and_retf_epilogue": sum(row["matching_epilogue"] for row in rows),
        "entries_with_any_return": sum(bool(row["returns"]) for row in rows),
        "entries_with_indirect_calls": sum(bool(row["indirect_calls"]) for row in rows),
        "entries_with_other_exit": sum(bool(row["other_exits"]) for row in rows),
    }


def write_review(path, rows):
    def loc(address):
        return f"0x{address:06X}"

    fields = [
        "address", "region", "ghidra_name", "entry_support", "known_role", "prologue",
        "returns", "frame_and_far_return", "matching_epilogue", "callers", "startup_rooted_call_target",
        "body_instruction_count", "max_decoded_address_exclusive", "boundary_targets", "indirect_calls", "other_exits",
        "overlapping_instruction_owners", "overlapping_body_owners", "flags",
    ]
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fields)
        writer.writeheader()
        for row in rows:
            output = row.copy()
            output["address"] = loc(row["address"])
            end = row["max_decoded_address_exclusive"]
            output["max_decoded_address_exclusive"] = loc(end) if end is not None else ""
            output["returns"] = " | ".join(
                " ".join((loc(address), kind, *teardown))
                for address, kind, teardown in row["returns"]
            )
            output["callers"] = " | ".join(f"{loc(site)} in {loc(owner)}" for owner, site in row["callers"])
            output["other_exits"] = " | ".join(f"{loc(address)} {reason}" for address, reason in row["other_exits"])
            for field in ("boundary_targets", "indirect_calls", "overlapping_instruction_owners", "overlapping_body_owners"):
                output[field] = " | ".join(map(loc, row[field]))
            output["flags"] = " | ".join(row["flags"])
            writer.writerow(output)


def check_flash_dispatch_call(program, images):
    """Check the unlisted 0x40FC0E entry through one resolved switch case."""
    far_call = 0x40ADA4
    caller = 0x411F39
    dispatch = 0x411E72
    key_table = 0x4126CB
    expected = {
        far_call: "9a 72 c7 57 40",
        0x411E97: "b9 0d 00 bb cb cf 2e 8b 07 3b 46 f8 74 08",
        0x411EAD: "2e ff 67 1a",
        caller - 1: "0e e8 d2 dc",
    }
    for address, hex_bytes in expected.items():
        encoded = bytes.fromhex(hex_bytes)
        if captured_bytes(images, address, len(encoded)) != encoded:
            raise ValueError(f"Unexpected dispatch bytes at {address:#x}")
    offset, segment = struct.unpack("<HH", captured_bytes(images, far_call + 1, 4))
    base = segment << 8
    if base + offset != dispatch or base + 0xCFCB != key_table:
        raise ValueError("Dispatcher address differs under the encoded CS")
    key, = struct.unpack("<H", captured_bytes(images, key_table, 2))
    case_offset, = struct.unpack("<H", captured_bytes(images, key_table + 13 * 2, 2))
    case = base + case_offset
    facts = walk_body(case, {caller}, make_decoder(program, images))
    if caller not in facts["boundary_targets"]:
        raise ValueError("Could not reach the caller from the resolved switch case")
    displacement, = struct.unpack("<h", captured_bytes(images, caller + 1, 2))
    target = base + ((caller + 3 - base + displacement) & 0xFFFF)
    if target != 0x40FC0E:
        raise ValueError(f"Unexpected CS-relative call target {target:#x}")
    return {
        "far_call": far_call, "dispatch_entry": dispatch, "segment": segment,
        "case_table": key_table, "case_key": key, "case_entry": case,
        "push_cs": caller - 1, "near_call": caller, "target": target,
    }


def main():
    artifacts = artifacts_directory()
    snapshot = json.loads((artifacts / "ghidra_functions.json").read_text(encoding="utf-8"))
    program_info = snapshot["program"]
    if (
        program_info["project_path"] != "/Pegasus Splitter App 0.41"
        or program_info["sha256"] != EXPECTED_INPUTS["application"][2]
        or program_info["language_id"] != LANGUAGE
    ):
        raise ValueError("Ghidra snapshot is from the wrong program or architecture")
    executable_ranges = {
        (int(row["start"], 16), int(row["end"], 16) + 1)
        for row in snapshot["memory_blocks"]
        if row["initialized"] and "x" in row["permissions"]
    }
    if executable_ranges != {(start, end) for _, start, end in CODE_RANGES}:
        raise ValueError("Ghidra executable blocks differ from the approved memory map")
    listed = {int(row["address"], 16): row["name"] for row in snapshot["items"]}
    if len(listed) != len(snapshot["items"]) or len(listed) != program_info["function_count"]:
        raise ValueError("Incomplete or duplicate Ghidra function snapshot")
    inputs = list(memory_inputs())
    images = {base: path.read_bytes() for _, base, path in inputs}
    start = perf_counter()
    with open_program(inputs) as program:
        rows = discover(program, images, listed)
        flash_dispatch_call = check_flash_dispatch_call(program, images)
    viable_listed = [
        row for row in rows if row["ghidra_name"] and row["entry_support"] != "conflicting entry or byte match"
    ]
    call_backed = [
        row for row in rows if row["callers"] and row["entry_support"] != "conflicting entry or byte match"
    ]
    anchored = [row for row in call_backed if row["startup_rooted_call_target"]]
    unlisted_calls = [row for row in call_backed if not row["ghidra_name"]]
    summary = {
        "input_sha256": {role: EXPECTED_INPUTS[role][2] for role, _, _ in inputs},
        "code_ranges": CODE_RANGES,
        "excluded_data_ranges": DATA_RANGES,
        "max_body_instructions": MAX_BODY_INSTRUCTIONS,
        "ghidra_entries": len(listed),
        "candidate_count": len(rows),
        "support_counts": dict(Counter(row["entry_support"] for row in rows)),
        "unlisted_direct_call_targets": len(unlisted_calls),
        "unlisted_direct_call_targets_matching_epilogues": sum(
            row["matching_epilogue"] for row in unlisted_calls
        ),
        "entries_hitting_body_limit": sum(
            any(reason == "instruction limit" for _, reason in row["other_exits"]) for row in rows
        ),
        "startup_rooted_direct_call_targets": coverage(anchored),
        "all_decoded_direct_call_targets": coverage(call_backed),
        "listed_entries_without_boundary_conflicts": coverage(viable_listed),
    }
    write_review(artifacts / "function_review.csv", rows)
    (artifacts / "inventory.json").write_text(
        json.dumps({
            "summary": summary,
            "targeted_checks": {"flash_dispatch_call": flash_dispatch_call},
            "functions": rows,
        }, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2))
    print(f"Inventory completed in {perf_counter() - start:.2f} seconds.")


if __name__ == "__main__":
    main()
