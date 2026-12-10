"""Audit diagnostic-format calls and comments in the saved Turbo186 listing."""

import argparse
import hashlib
import json
import re
from pathlib import Path

from helpers.ghidra.project import open_saved_program
from helpers.project.paths import artifacts_directory, pm25ld020_firmware_path


BASE = 0x400000
CALL_BYTES = bytes.fromhex("9a 63 00 00 ff")
IMMEDIATE = re.compile(r"-?0x[0-9a-f]+", re.I)


def read_format(image, site):
    start = site - BASE
    if not 0 <= start < len(image):
        return None
    end = image.find(b"\0", start, start + 512)
    if end <= start:
        return None
    raw = image[start:end]
    if all(32 <= byte <= 126 or byte in (9, 10, 13) for byte in raw):
        return raw.decode("ascii")
    return None


def incoming(program, instruction):
    address = instruction.getAddress()
    previous = instruction.getPrevious()
    if previous is not None and address.equals(previous.getFallThrough()):
        yield previous
    for ref in program.getReferenceManager().getReferencesTo(address):
        if ref.getReferenceType().isJump():
            source = program.getListing().getInstructionAt(ref.getFromAddress())
            if source is not None:
                yield source


def contexts(program, call):
    """Collect the last two pushes on each incoming path."""
    pending = [(call, [], [])]
    paths = []
    while pending:
        current, pushes, trace = pending.pop()
        if len(trace) >= 16:
            paths.append((pushes, trace))
            continue
        parents = list(incoming(program, current))
        if not parents:
            paths.append((pushes, trace))
        for instruction in parents:
            assembly = str(instruction)
            address = str(instruction.getAddress())
            evidence = [[address, bytes(instruction.getBytes()).hex(" "), assembly], *trace]
            if address in {row[0] for row in trace}:
                paths.append((pushes, evidence))
            elif assembly.startswith("PUSH "):
                values = [*pushes, assembly[5:]]
                if len(values) == 2:
                    paths.append((values, evidence))
                else:
                    pending.append((instruction, values, evidence))
            elif instruction.getFlowType().isCall() or re.match(
                r"^(?:POP|ENTER|LEAVE|RET|IRET|PUSHA)|^[A-Z]+ SP(?:,|$)", assembly
            ):
                paths.append((pushes, evidence))
            else:
                pending.append((instruction, pushes, evidence))
    return paths


def caller_segments(program, owner):
    if owner is None:
        return []
    listing = program.getListing()
    entry = owner.getEntryPoint()
    segments = set()
    for ref in program.getReferenceManager().getReferencesTo(entry):
        instruction = listing.getInstructionAt(ref.getFromAddress())
        if instruction is None:
            continue
        data = bytes(instruction.getBytes())
        if len(data) == 5 and data[0] in (0x9A, 0xEA):
            segment = int.from_bytes(data[3:5], "little")
            offset = int.from_bytes(data[1:3], "little")
            if (segment << 8) + offset == entry.getOffset():
                segments.add(segment)
    return sorted(segments)


def resolve(image, pushes, segments):
    if len(pushes) != 2 or not IMMEDIATE.fullmatch(pushes[0]):
        return []
    offset = int(pushes[0], 16) & 0xFFFF
    if IMMEDIATE.fullmatch(pushes[1]):
        segments = [int(pushes[1], 16) & 0xFFFF]
    elif pushes[1] != "CS":
        return []
    return [{"segment": f"{s:04x}", "address": f"{address:08x}",
             "text": read_format(image, address)}
            for s in segments if (address := (s << 8) + offset)]


def collect(program, image):
    from ghidra.program.model.listing import CommentType

    listing = program.getListing()
    functions = program.getFunctionManager()
    space = program.getAddressFactory().getDefaultAddressSpace()
    report = []
    for offset in range(len(image) - len(CALL_BYTES) + 1):
        if not image.startswith(CALL_BYTES, offset):
            continue
        address = space.getAddress(BASE + offset)
        call = listing.getInstructionAt(address)
        owner = functions.getFunctionContaining(address)
        decoded = call is not None and bytes(call.getBytes()) == CALL_BYTES
        comments = {str(kind): str(value) for kind in CommentType.values()
                    if (value := listing.getComment(kind, address)) is not None}
        segments = caller_segments(program, owner)
        report.append({
            "site": str(address),
            "containing_code_unit": str(listing.getCodeUnitContaining(address)),
            "function": str(owner.getEntryPoint()) if owner is not None else None,
            "function_name": str(owner.getName()) if owner is not None else None,
            "decoded_call": decoded,
            "comments": comments,
            "paths": [{"pushes_reverse_order": pushes, "context": trace,
                       "format_candidates": resolve(image, pushes, segments)}
                      for pushes, trace in contexts(program, call)] if decoded else [],
        })
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ghidra-install", required=True, type=Path)
    parser.add_argument("--java-home", required=True, type=Path)
    parser.add_argument("--output", choices=("before.json", "after.json"), default="before.json")
    args = parser.parse_args()
    artifacts = artifacts_directory()
    image = pm25ld020_firmware_path().read_bytes()
    with open_saved_program(args.ghidra_install, args.java_home, artifacts) as program:
        if (str(program.getLanguageID()) != "x86:LE:16:Turbo186"
                or program.getImageBase().getOffset() != BASE
                or str(program.getExecutableSHA256()) != hashlib.sha256(image).hexdigest()):
            raise ValueError("Saved Ghidra target differs from the canonical Turbo186 image")
        rows = collect(program, image)
    (artifacts / args.output).write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    print(f"{len(rows)} byte candidates, {sum(row['decoded_call'] for row in rows)} decoded")


if __name__ == "__main__":
    main()
