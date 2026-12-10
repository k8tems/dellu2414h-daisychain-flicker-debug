"""Inventory immediate Turbo186 transfers into the flash tail."""

import argparse
import json
import struct
from collections import Counter
from pathlib import Path

from helpers.ghidra.project import open_saved_program
from helpers.project.paths import artifacts_directory, pm25ld020_firmware_path


BASE = 0x400000
TAIL_START = 0x42F186
BOOT_STUB = 0x43FFC0
KNOWN_SUSPECT_SITE = 0x420080
FAR_OPCODES = {0x9A: "CALLF", 0xEA: "JMPF"}
PREFIXES = b"\x26\x2e\x36\x3e\x64\x65\x67"


def near_displacement(core):
    if len(core) == 2 and (core[0] == 0xEB or 0x70 <= core[0] <= 0x7F
                           or 0xE0 <= core[0] <= 0xE3):
        return int.from_bytes(core[-1:], "little", signed=True)
    if (len(core) == 3 and core[0] == 0xE9
        or len(core) == 4 and core[0] == 0x0F and 0x80 <= core[1] <= 0x8F):
        return int.from_bytes(core[-2:], "little", signed=True)
    return None


def collect(program, image, tail_start):
    from ghidra.program.model.address import AddressSet
    from ghidra.util.task import TaskMonitor

    listing = program.getListing()
    manager = program.getFunctionManager()
    references = program.getReferenceManager()
    at = program.getAddressFactory().getDefaultAddressSpace().getAddress
    image_end = BASE + len(image) - 1
    firmware = AddressSet(at(BASE), at(image_end)).intersect(
        program.getMemory().getLoadedAndInitializedAddressSet()
    )
    undefined = listing.getUndefinedRanges(firmware, True, TaskMonitor.DUMMY)
    rows = []
    listed_far_opcodes = set()

    def describe(address):
        function = manager.getFunctionContaining(address)
        instruction = listing.getInstructionContaining(address)
        return {
            "address": str(address),
            "function": function.getName() if function else None,
            "entry": str(function.getEntryPoint()) if function else None,
            "instruction_address": str(instruction.getAddress()) if instruction else None,
            "instruction": str(instruction) if instruction else None,
            "unit": ("instruction_start" if instruction and instruction.getAddress() == address
                     else "inside_instruction" if instruction else "undefined"
                     if undefined.contains(address) else "defined_data"),
        }

    def in_tail(address):
        return address.hasSameAddressSpace(at(BASE)) and tail_start <= address.getOffset() <= image_end

    def record(site, target, kind, raw, evidence, encoded_pointer=None, near_targets=None):
        destination = describe(target)
        source = describe(site)
        previous = listing.getInstructionBefore(site)
        inbound = [
            str(ref.getFromAddress()) for ref in references.getReferencesTo(site)
            if ref.getReferenceType().isFlow()
        ]
        stored_refs = [
            {"target": str(ref.getToAddress()), "type": str(ref.getReferenceType())}
            for ref in references.getReferencesFrom(site) if ref.getReferenceType().isFlow()
        ]
        index = target.getOffset() - BASE
        window = image[index:]
        fill = len(window) - len(window.lstrip(window[:1])) if window[0] in (0, 255) else 0
        if fill >= 8:
            assessment = "target_in_ff_run" if window[0] == 255 else "target_in_zero_run"
        elif target.getOffset() == BOOT_STUB:
            assessment = "known_boot_stub_entry"
        elif destination["unit"] == "instruction_start":
            assessment = "target_at_listed_instruction"
        else:
            assessment = "target_" + destination["unit"]
        rows.append({
            "kind": kind,
            "evidence": evidence,
            "encoded_pointer": encoded_pointer,
            "near_target_evidence": near_targets,
            "source": source,
            "source_bytes": raw.hex(" "),
            "inbound_flow_reference_count": len(inbound),
            "inbound_flow_reference_sample": inbound[:8],
            "preceding_fallthrough": str(previous.getAddress())
            if previous and previous.getFallThrough() == site else None,
            "stored_flow_references": stored_refs,
            "target": destination,
            "target_bytes": window[:16].hex(" "),
            "target_fill_run": fill,
            "assessment": assessment,
        })

    def far_transfer(site, raw, evidence):
        offset, segment = struct.unpack_from("<HH", raw, len(raw) - 4)
        target = at((segment << 8) + offset)
        if in_tail(target):
            record(site, target, FAR_OPCODES[raw[-5]], raw, evidence, f"{segment:04x}:{offset:04x}")

    for instruction in listing.getInstructions(firmware, True):
        site = instruction.getAddress()
        raw = bytes(instruction.getBytes())
        core = raw.lstrip(PREFIXES)
        if len(core) == 5 and core[0] in FAR_OPCODES:
            listed_far_opcodes.add(site.getOffset() - BASE + len(raw) - len(core))
            far_transfer(site, raw, "listed_immediate_far")
            continue
        displacement = near_displacement(core)
        if displacement is None:
            continue
        # An override can make a jump appear to be a call. The opcode still
        # identifies a relative branch, while each target has its own origin.
        flat_target = site.add(len(raw) + displacement)
        default_targets = list(instruction.getDefaultFlows())
        effective_targets = list(instruction.getFlows())
        stored_targets = [
            ref.getToAddress() for ref in references.getReferencesFrom(site)
            if ref.getReferenceType().isFlow()
        ]
        target_evidence = {
            "flat_relative": [str(flat_target)],
            "default_flows": [str(address) for address in default_targets],
            "effective_flows": [str(address) for address in effective_targets],
            "stored_flow_references": [str(address) for address in stored_targets],
            "flow_override": str(instruction.getFlowOverride()),
        }
        for target in {flat_target, *default_targets, *effective_targets, *stored_targets}:
            if in_tail(target):
                record(site, target, "near_jump", raw, "listed_near_jump_cs_unverified",
                       near_targets=target_evidence)

    for index, opcode in enumerate(image[:-4]):
        if opcode not in FAR_OPCODES or index in listed_far_opcodes:
            continue
        raw = image[index:index + 5]
        offset, segment = struct.unpack_from("<HH", raw, 1)
        if tail_start <= (segment << 8) + offset <= image_end:
            site = at(BASE + index)
            evidence = ("undefined_opcode_match" if undefined.contains(site, site.add(4))
                        else "opcode_match_overlapping_listing")
            far_transfer(site, raw, evidence)

    rows.sort(key=lambda row: (row["source"]["address"], row["target"]["address"], row["evidence"]))
    tail_functions = [
        {"entry": str(function.getEntryPoint()), "name": function.getName()}
        for function in manager.getFunctions(AddressSet(at(tail_start), at(image_end)), True)
    ]
    return {
        "language": str(program.getLanguageID()),
        "sha256": str(program.getExecutableSHA256()),
        "tail_range": [str(at(tail_start)), str(at(image_end))],
        "tail_boundary_bytes": image[tail_start - BASE:tail_start - BASE + 16].hex(" "),
        "preceding_bytes": image[max(0, tail_start - BASE - 16):tail_start - BASE].hex(" "),
        "known_boot_stub": describe(at(BOOT_STUB)),
        "known_suspect_source": describe(at(KNOWN_SUSPECT_SITE)),
        "known_suspect_source_bytes": image[KNOWN_SUSPECT_SITE - BASE:
                                            KNOWN_SUSPECT_SITE - BASE + 8].hex(" "),
        "tail_function_entries": tail_functions,
        "counts_by_evidence": dict(Counter(row["evidence"] for row in rows)),
        "transfers": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ghidra-install", type=Path, required=True)
    parser.add_argument("--java-home", type=Path, required=True)
    parser.add_argument("--tail-start", type=lambda value: int(value, 0), default=TAIL_START)
    options = parser.parse_args()
    artifacts = artifacts_directory()
    image = pm25ld020_firmware_path().read_bytes()
    if not BASE <= options.tail_start < BASE + len(image):
        parser.error("tail start must be inside the image")
    with open_saved_program(options.ghidra_install, options.java_home, artifacts) as program:
        if (str(program.getLanguageID()), program.getImageBase().getOffset(),
            str(program.getExecutableSHA256())) != (
                "x86:LE:16:Turbo186", BASE,
                "3ef10551ba65d2f060e6bd3592276b1510cf98638ff63b5295151072bdc969d6",
        ):
            raise ValueError("Expected the canonical Turbo186 PM25LD020 Ghidra program")
        report = collect(program, image, options.tail_start)
    (artifacts / "flash_tail_transfers.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(f"{len(report['transfers'])} flash-tail transfers or opcode matches")


if __name__ == "__main__":
    main()
