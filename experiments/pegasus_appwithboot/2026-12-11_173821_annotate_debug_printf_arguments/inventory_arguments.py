"""Recover Pegasus format arguments with the Ghidra Turbo186 decoder."""

import json
import re
import struct
from collections import defaultdict, deque
from functools import lru_cache

from helpers.ghidra.program import IMAGE_BASE, open_program
from helpers.project.paths import EXPECTED_PEGASUS_SHA256, artifacts_directory, pegasus_firmware_path


CALL_BYTES = bytes.fromhex("9a 63 00 00 ff")
IMMEDIATE = re.compile(r"-?0x[0-9a-f]+|[0-9]+", re.I)
REGISTER = re.compile(r"[ABCD][XHL]|SI|DI|BP|SP|[CDEFS]S")
CONVERSION = re.compile(r"%([-+ #0]*)(\*|\d+)?(?:\.(\*|\d+))?(hh|ll|[hlLzjt])?([diuoxXfFeEgGaAcspn%])")
ROOT_SEGMENTS = {0x400000: 0x4000, 0x43E01E: 0x43E0}


def in_code(address):
    return (0x400000 <= address < 0x439092 and not 0x41D07B <= address < 0x41D0FB
            or 0x43DFC0 <= address < 0x43E000 or 0x43E000 <= address < 0x43EF20
            or 0x43FFC0 <= address < 0x440000)


def make_decoder(program, image):
    from ghidra.app.util import PseudoDisassembler
    from ghidra.program.model.lang import UnknownInstructionException
    from ghidra.program.model.mem import MemoryAccessException

    engine = PseudoDisassembler(program)
    space = program.getAddressFactory().getDefaultAddressSpace()

    @lru_cache(maxsize=None)
    def decode(address):
        if not in_code(address):
            return None
        try:
            instruction = engine.disassemble(space.getAddress(address))
        except (UnknownInstructionException, MemoryAccessException):
            return None
        if instruction is None:
            return None
        size = instruction.getLength()
        raw = image[address - IMAGE_BASE:address - IMAGE_BASE + size]
        flow = instruction.getFlowType()
        targets = tuple(int(target.getOffset()) for target in instruction.getFlows())
        segment = None
        if len(raw) == 5 and raw[0] in (0x9A, 0xEA):
            offset, segment = struct.unpack_from("<HH", raw, 1)
            targets = ((segment << 8) + offset,)
        elif flow.isCall() or flow.isJump():
            if raw[0] in (0xE8, 0xE9, 0xEB, *range(0x70, 0x80), *range(0xE0, 0xE4)):
                targets = (address + size + int.from_bytes(raw[1:], "little", signed=True),)
        fall = instruction.getFallThrough()
        return (str(instruction), size, flow.isCall(), targets, segment,
                int(fall.getOffset()) if fall is not None else None)

    return decode


def collect_flow(decode, roots, references):
    """Follow decoded branches and fall-through, retaining segment-changing edges."""
    added_edges = defaultdict(set)
    for address, rows in references.items():
        for row in rows:
            if "JUMP" in row["type"]:
                added_edges[int(row["from"], 16)].add(int(address, 16))
    pending = deque(set(roots) | added_edges.keys())
    decoded = {}
    parents = defaultdict(set)
    same_cs = defaultdict(set)
    seeds = defaultdict(set)
    for address, segment in ROOT_SEGMENTS.items():
        seeds[address].add(segment)
    while pending:
        address = pending.popleft()
        if address in decoded:
            continue
        instruction = decode(address)
        if instruction is None:
            continue
        decoded[address] = instruction
        _, _, call, targets, segment, fall = instruction
        if fall is not None:
            parents[fall].add(address)
            same_cs[address].add(fall)
            pending.append(fall)
        for target in set(targets) | added_edges[address]:
            if not in_code(target):
                continue
            if segment is not None:
                seeds[target].add(segment)
            else:
                same_cs[address].add(target)
                if not call:
                    parents[target].add(address)
            pending.append(target)

    segments = defaultdict(set)
    frontier = deque((address, cs) for address, values in seeds.items() for cs in values)
    while frontier:
        address, cs = frontier.popleft()
        if not 0 <= address - (cs << 8) <= 0xFFFF or cs in segments[address]:
            continue
        segments[address].add(cs)
        frontier.extend((target, cs) for target in same_cs[address])
    return decoded, parents, segments


def read_format(image, address):
    start = address - IMAGE_BASE
    if not 0 <= start < len(image):
        return None
    end = image.find(b"\0", start, start + 512)
    if end <= start:
        return None
    raw = image[start:end]
    if all(32 <= byte <= 126 or byte in (9, 10, 13) for byte in raw):
        return raw.decode("ascii")
    return None


def after_call_cleanup(image, site, length=5):
    offset = site - IMAGE_BASE + length
    for _ in range(3):
        if image[offset:offset + 1] not in (b"\xeb", b"\xe9"):
            break
        length = 2 if image[offset] == 0xeb else 3
        offset += length + int.from_bytes(image[offset + 1:offset + length], "little", signed=True)
    tail = image[offset:offset + 4] if offset >= 0 else b""
    if tail.startswith(b"\x83\xc4"):
        count = int.from_bytes(tail[2:3], "little", signed=True)
    elif tail.startswith(b"\x81\xc4"):
        count = int.from_bytes(tail[2:4], "little", signed=True)
    else:
        return None
    return count // 2 if 4 <= count <= 128 and count % 2 == 0 else None


def operand_text(operand):
    if IMMEDIATE.fullmatch(operand):
        return f"0x{int(operand, 0) & 0xffff:04X}"
    return operand


def stacking_paths(site, count, parents, decoded):
    """Walk control flow back to pushes without crossing a stack adjustment."""
    pending = [(site, (), (), 0)]
    finished = []
    while pending and len(finished) < 128:
        current, pushes, trace, skip = pending.pop()
        if len(pushes) >= count or len(trace) >= 40:
            finished.append((pushes, trace))
            continue
        predecessors = sorted((parents[current] & decoded.keys()) - set(trace))
        if not predecessors:
            finished.append((pushes, trace))
        for pred in predecessors:
            assembly, _, call, _, _, _ = decoded[pred]
            if assembly.startswith("PUSH "):
                values = pushes if skip else (*pushes, (pred, assembly[5:]))
                pending.append((pred, values, (*trace, pred), max(0, skip - 1)))
            elif cleanup := re.fullmatch(r"ADD SP,(0x[0-9a-f]+)", assembly):
                size = int(cleanup[1], 16)
                if 0 < size <= 128 and size % 2 == 0:
                    pending.append((pred, pushes, (*trace, pred), skip + size // 2))
            elif re.fullmatch(r"POP (?!SP|BP)[A-Z]+", assembly):
                pending.append((pred, pushes, (*trace, pred), skip + 1))
            elif (call and not skip
                  or re.match(r"^(ENTER|LEAVE|RET|IRET|PUSHA)|^[A-Z]+ SP(?:,|$)", assembly)):
                finished.append((pushes, trace))
            else:
                pending.append((pred, pushes, (*trace, pred), skip))
    return finished, bool(pending)


def source_value(operand, push, trace, parents, decoded, depth=0):
    """Follow straight-line MOV definitions. Keep memory and live-ins symbolic."""
    if depth >= 4:
        return operand_text(operand)
    current = push
    for _ in range(16):
        if current in trace and trace.index(current) + 1 < len(trace):
            pred = trace[trace.index(current) + 1]
        elif len(parents[current] & decoded.keys()) == 1:
            pred, = parents[current] & decoded.keys()
        else:
            break
        asm, _, call, _, _, _ = decoded[pred]
        if call:
            if operand in ("AX", "AL"):
                return f"{operand} after {asm} at 0x{pred:06X}"
            break
        if asm.startswith(("ENTER ", "LEAVE", "RET")):
            break
        current = pred
        if asm == "CBW" and operand == "AX":
            low = source_value("AL", pred, trace, parents, decoded, depth + 1)
            if low != "AL":
                return f"sign_extend8({low.removeprefix('byte ptr ')})"
            break
        match = re.fullmatch(r"([A-Z]+) ([^,]+),\s*(.+)", asm)
        if match is None:
            if asm == f"POP {operand}" or re.fullmatch(rf"(?:INC|DEC|NEG|NOT|MUL|DIV) {re.escape(operand)}", asm):
                break
            continue
        operation, target, source = match.groups()
        if target == operand:
            if operation == "MOV":
                return source_value(source, pred, trace, parents, decoded, depth + 1)
            if operation in ("XOR", "SUB") and source == target:
                return "0x0000"
            if operation in ("AND", "OR", "ADD", "SUB", "SHL", "SHR") and IMMEDIATE.fullmatch(source):
                original = source_value(operand, pred, trace, parents, decoded, depth + 1)
                if original != operand:
                    return f"{operation.lower()}16({original}, {operand_text(source)})"
            break
        if REGISTER.fullmatch(operand) and operand.endswith("X") and target in (operand[0] + "H", operand[0] + "L"):
            if target.endswith("H") and operation == "MOV" and IMMEDIATE.fullmatch(source) and int(source, 0) == 0:
                low = source_value(operand[0] + "L", pred, trace, parents, decoded, depth + 1)
                if low != operand[0] + "L":
                    return f"zero_extend8({low.removeprefix('byte ptr ')})"
            break
    return operand_text(operand)


def number(value):
    return int(value, 0) if IMMEDIATE.fullmatch(value) else None


def arguments_for_format(image, fmt, values):
    """Identify simple constant %s pointers when their word layout is corroborated."""
    sections = list(CONVERSION.finditer(fmt))
    spans = sum(item.group().count("%") for item in sections)
    if spans != fmt.count("%") or any(item.group(4) not in (None, "h", "hh") for item in sections):
        return []
    consuming = [item for item in sections if item.group(5) != "%"]
    if any(item.group(5) not in "diuoxXcsp" for item in consuming):
        return []
    minimum_words = sum(1 + (item.group(2) == "*") + (item.group(3) == "*") for item in consuming)
    string_count = sum(item.group(5) == "s" for item in consuming)
    if not string_count or len(values) != minimum_words + string_count:
        return []
    index = 0
    resolved = []
    for item in consuming:
        index += (item.group(2) == "*") + (item.group(3) == "*")
        if item.group(5) == "s":
            offset, segment = map(number, values[index:index + 2])
            if offset is not None and segment is not None:
                address = (segment << 8) + offset
                string = read_format(image, address)
                if string is not None:
                    resolved.append({"word_index": index + 2, "address": f"{address:08x}", "string": string})
            index += 2
        else:
            index += 1
    return resolved


def inspect(program, image, refs, snapshot, wrappers):
    decode = make_decoder(program, image)
    roots = set(ROOT_SEGMENTS) | {int(row["address"], 16) for row in snapshot["functions"]}
    references = snapshot["callsite_references"]
    wrapper_sites = {int(row["from"], 16): int(wrapper, 16)
                     for wrapper, rows in wrappers.items() for row in rows if "CALL" in row["type"]}
    decoded, parents, segments = collect_flow(decode, roots | refs | wrapper_sites.keys(), references)
    # The anchored PUSH CS / PUSH imm suffix recovers setup blocks that
    # Ghidra's function bodies omit after an indirect switch jump.
    for instruction_end in refs | {
        int(row["from"], 16) for rows in references.values()
        for row in rows if "JUMP" in row["type"]
    }:
        for suffix in (4, 3):
            prefix = instruction_end - IMAGE_BASE - suffix
            if image[prefix:prefix + 2] != bytes((0x0e, 0x68 if suffix == 4 else 0x6a)):
                continue
            address = IMAGE_BASE + prefix
            if any(decoded[pred][0].startswith("PUSH ") for pred in parents[address] & decoded.keys()):
                continue
            roots.add(address)
            for distance in range(1, 7):
                start = IMAGE_BASE + prefix - distance
                instruction = decode(start)
                if instruction and instruction[0].startswith("PUSH ") and instruction[5] == IMAGE_BASE + prefix:
                    roots.add(start)
    decoded, parents, segments = collect_flow(decode, roots | refs | wrapper_sites.keys(), references)
    raw_hits = {IMAGE_BASE + index for index in range(len(image)) if image.startswith(CALL_BYTES, index)}
    rows = []
    for site in sorted(raw_hits | refs | wrapper_sites.keys()):
        wrapper = wrapper_sites.get(site)
        instruction = decode(site)
        stack_end = site
        if wrapper and instruction and instruction[1] == 3 and image[site - IMAGE_BASE - 1] == 0x0e:
            # Near CALL with an explicit return segment for the RETF wrapper.
            stack_end -= 1
        count = after_call_cleanup(image, site, instruction[1] if instruction else 5)
        paths, capped = stacking_paths(stack_end, count or (3 if wrapper else 2), parents, decoded)
        findings = []
        for pushes, trace in paths:
            values = [source_value(operand, address, trace, parents, decoded) for address, operand in pushes]
            candidates = []
            if len(values) >= 2 and (offset := number(values[0])) is not None:
                segment = number(values[1])
                choices = segments[site] if values[1] == "CS" else [] if segment is None else [segment]
                for cs in sorted(choices):
                    address = (cs << 8) + offset
                    fmt = read_format(image, address)
                    candidates.append({
                        "address": f"{address:08x}", "segment": f"0x{cs:04X}", "format": fmt,
                        "string_arguments": arguments_for_format(image, fmt, values[2:]) if fmt else [],
                    })
            findings.append({
                "pushes": [[f"{address:08x}", operand] for address, operand in pushes],
                "values": values, "format_candidates": candidates,
                "trace": [[f"{address:08x}", decoded[address][0]] for address in reversed(trace)],
            })
        rows.append({
            "site": f"{site:08x}", "raw_encoding": site in raw_hits, "live_reference": site in refs,
            "wrapper_target": f"{wrapper:08x}" if wrapper else None,
            "code_reached": site in decoded, "cleanup_words": count, "path_limit_reached": capped,
            "cs_candidates": [f"0x{seg:04X}" for seg in sorted(segments[site])], "paths": findings,
        })
    return {"image_sha256": EXPECTED_PEGASUS_SHA256, "calls": rows}


def main():
    directory = artifacts_directory()
    image = pegasus_firmware_path().read_bytes()
    live_refs = json.loads((directory / "live_references.json").read_text(encoding="utf-8"))
    refs = {int(item["from"], 16) for item in live_refs["items"] if "CALL" in item["type"]}
    snapshot = json.loads((directory / "live_functions_and_edges.json").read_text(encoding="utf-8"))
    wrappers = json.loads((directory / "wrapper_references.json").read_text(encoding="utf-8"))
    with open_program() as program:
        report = inspect(program, image, refs, snapshot, wrappers)
    (directory / "argument_inventory.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{len(report['calls'])} direct candidates and wrapper call sites")


if __name__ == "__main__":
    main()
