"""Inventory indirect far calls and collect pointer-initialization evidence."""

import argparse
import hashlib
import json
import re
import struct
from collections import Counter, defaultdict
from pathlib import Path

from helpers.ghidra.project import open_saved_program
from helpers.project.paths import artifacts_directory, pm25ld020_firmware_path


IMAGE_BASE = 0x400000
STARTUP_SOURCE = 0x2F200
STARTUP_DESTINATION = 0x0D00
STARTUP_END = 0x1C40
CONTEXT_ADDRESSES = (0x40004E, 0x40030E, 0x40057A, 0x400361, 0x4084E0,
                     0x40E644, 0x420BE9)
TABLE_BASE_SLOTS = {0x0E2C, 0x1C4E, 0x1C54, 0x1C56, 0x1C66, 0x1C6C,
                    0x1C6E, 0x2AB6, 0x2E58}
HEX_LITERAL = re.compile(r"(?<![\w])0x[0-9a-f]+\b", re.IGNORECASE)
MEMORY_OPERAND = re.compile(r"\[[^\]]+\]")
BX_ASSIGNMENT = re.compile(r"^(?:MOV|LES|LDS|LEA|POP|ADD|SUB|XCHG) BX(?:,|$)")


def instruction_context(listing, address, before=8, after=4):
    center = listing.getInstructionAt(address)
    rows = [center]
    for _ in range(before):
        previous = rows[0].getPrevious()
        if previous is None or not previous.getMaxAddress().next().equals(rows[0].getAddress()):
            break
        rows.insert(0, previous)
    for _ in range(after):
        following = rows[-1].getNext()
        if following is None or not rows[-1].getMaxAddress().next().equals(following.getAddress()):
            break
        rows.append(following)
    return [[str(row.getAddress()), bytes(row.getBytes()).hex(" "), str(row)] for row in rows]


def collect(program, image):
    from ghidra.program.model.symbol import RefType

    listing = program.getListing()
    functions = program.getFunctionManager()
    calls = defaultdict(list)
    contexts = {}
    bx_predecessors = Counter()
    direct_slots = set()
    for instruction in listing.getInstructions(True):
        flow = instruction.getFlowType()
        if not (flow.isCall() and flow.isComputed()):
            continue
        assembly = str(instruction)
        if not assembly.startswith("CALLF "):
            continue
        address = instruction.getAddress()
        encoding = bytes(instruction.getBytes())
        owner = functions.getFunctionContaining(address)
        operand = assembly.split(maxsplit=1)[1]
        calls[operand].append(
            {"site": str(address), "bytes": encoding.hex(" "),
             "owner": str(owner.getEntryPoint()) if owner is not None else None}
        )
        if len(encoding) == 4 and encoding.startswith(b"\xff\x1e"):
            direct_slots.add(int.from_bytes(encoding[2:], "little"))
        else:
            contexts[str(address)] = instruction_context(listing, address)
            if operand.startswith("[BX"):
                preceding = next((row for row in reversed(contexts[str(address)])
                                  if row[0] < str(address) and BX_ASSIGNMENT.match(row[2])),
                                 None)
                calls[operand][-1]["nearby_bx_assignment"] = preceding
                bx_predecessors[preceding[2] if preceding else "(none)"] += 1

    slots = {}
    table_base_references = defaultdict(list)
    registration_xrefs = []
    space = program.getAddressFactory().getDefaultAddressSpace()
    for address in CONTEXT_ADDRESSES:
        at = space.getAddress(address)
        if listing.getInstructionAt(at) is not None:
            before = 64 if address == 0x420BE9 else 30
            contexts[str(at)] = instruction_context(listing, at, before=before, after=32)
    for ref in program.getReferenceManager().getReferencesTo(space.getAddress(0x40138E)):
        address = ref.getFromAddress()
        if listing.getInstructionAt(address) is not None:
            registration_xrefs.append(str(address))
            contexts[str(address)] = instruction_context(listing, address)
    for slot in sorted(direct_slots):
        initial = None
        if STARTUP_DESTINATION <= slot and slot + 4 <= STARTUP_END:
            source = STARTUP_SOURCE + slot - STARTUP_DESTINATION
            offset, segment = struct.unpack_from("<HH", image, source)
            initial = f"{segment:04x}:{offset:04x}"
        slots[f"{slot:04x}"] = {"startup_copy_value": initial, "references": []}

    for instruction in listing.getInstructions(True):
        assembly = str(instruction)
        literals = {int(item.group(), 16) for item in HEX_LITERAL.finditer(assembly)}
        if not any(0x600 <= value <= 0x1C45 or value in TABLE_BASE_SLOTS
                   for value in literals):
            continue
        for index in range(instruction.getNumOperands()):
            operand = instruction.getDefaultOperandRepresentation(index)
            memory = MEMORY_OPERAND.search(operand)
            values = {int(item.group(), 16) for item in HEX_LITERAL.finditer(operand)}
            operand_type = instruction.getOperandRefType(index)
            for base in TABLE_BASE_SLOTS.intersection(values):
                if memory and operand_type and operand_type.isWrite():
                    address = instruction.getAddress()
                    table_base_references[f"{base:04x}"].append(str(address))
                    contexts[str(address)] = instruction_context(listing, address)
            for slot in direct_slots:
                # Include nearby displacements for overlapping word/dword
                # operations. Match exact bytes for immediate pointer bases.
                relevant = values.intersection(
                    range(slot - 3 if memory else slot, slot + 4)
                )
                if not relevant:
                    continue
                if not memory:
                    kind = "literal"
                elif operand_type and operand_type.isWrite():
                    kind = "write"
                elif operand_type and operand_type.isRead():
                    kind = "read"
                else:
                    kind = "memory"
                if operand_type == RefType.INDIRECTION:
                    kind = "indirect_call"
                address = instruction.getAddress()
                owner = functions.getFunctionContaining(address)
                slots[f"{slot:04x}"]["references"].append(
                    {"site": str(address), "assembly": assembly, "operand": operand,
                     "kind": kind,
                     "owner": str(owner.getEntryPoint()) if owner is not None else None}
                )
                if kind == "write":
                    contexts[str(address)] = instruction_context(listing, address, before=14)
    return {"calls_by_operand": dict(sorted(calls.items())), "direct_slots": slots,
            "registration_xrefs": registration_xrefs,
            "nearby_bx_assignment_counts": bx_predecessors.most_common(),
            "table_base_writer_candidates": table_base_references,
            "instruction_contexts": contexts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ghidra-install", required=True, type=Path)
    parser.add_argument("--java-home", required=True, type=Path)
    args = parser.parse_args()
    artifact_dir = artifacts_directory()
    image = pm25ld020_firmware_path().read_bytes()
    with open_saved_program(args.ghidra_install, args.java_home, artifact_dir) as program:
        if str(program.getLanguageID()) != "x86:LE:16:Turbo186":
            raise ValueError(f"Unexpected Ghidra language: {program.getLanguageID()}")
        if program.getImageBase().getOffset() != IMAGE_BASE:
            raise ValueError(f"Unexpected image base: {program.getImageBase()}")
        if str(program.getExecutableSHA256()) != hashlib.sha256(image).hexdigest():
            raise ValueError("Saved Ghidra program and canonical dump differ")
        report = collect(program, image)
    (artifact_dir / "pointer_slots.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    calls = report["calls_by_operand"]
    print(f"{sum(map(len, calls.values()))} far calls across {len(calls)} operand forms")


if __name__ == "__main__":
    main()
