"""Capture saved Turbo186 listing evidence and nearby encoded far targets."""

import argparse
import json
import struct
from collections import defaultdict
from pathlib import Path

from helpers.ghidra.project import open_saved_program
from helpers.project.paths import artifacts_directory, pm25ld020_firmware_path


BASE = 0x400000
SURVEY_END = 0x4010FF


def row(instruction):
    return [str(instruction.getAddress()), bytes(instruction.getBytes()).hex(" "),
            str(instruction)]


def collect(program, image):
    from ghidra.app.decompiler import DecompInterface
    from ghidra.app.util import PseudoDisassembler
    from ghidra.program.model.address import AddressSet
    from ghidra.util.task import TaskMonitor

    space = program.getAddressFactory().getDefaultAddressSpace()
    at = space.getAddress
    listing = program.getListing()
    manager = program.getFunctionManager()
    reference_manager = program.getReferenceManager()
    area = AddressSet(at(BASE), at(SURVEY_END))
    instructions = [row(ins) for ins in listing.getInstructions(area, True)]
    transfers = defaultdict(list)
    for index, opcode in enumerate(image[:-4]):
        if opcode not in (0x9A, 0xEA) or image[index + 4] != 0x40:
            continue
        offset, segment = struct.unpack_from("<HH", image, index + 1)
        if segment > 0x4008:
            continue
        destination = (segment << 8) + offset
        site = at(BASE + index)
        decoded = listing.getInstructionAt(site)
        refs = reference_manager.getReferencesFrom(site)
        transfers[f"{segment:04x}:{offset:04x}"].append({
            "site": str(site),
            "opcode": "CALLF" if opcode == 0x9A else "JMPF",
            "destination": str(at(destination)),
            "listing": str(decoded) if decoded else None,
            "matching_reference": any(ref.getToAddress() == at(destination) for ref in refs),
        })

    decompiler = DecompInterface()
    decompiler.openProgram(program)
    pseudo = PseudoDisassembler(program)
    functions = {}
    try:
        for function in manager.getFunctions(area, True):
            entry = function.getEntryPoint()
            result = decompiler.decompileFunction(function, 8, TaskMonitor.DUMMY)
            code = result.getDecompiledFunction()
            references = [{"site": str(ref.getFromAddress()), "type": str(ref.getReferenceType())}
                          for ref in reference_manager.getReferencesTo(entry)]
            functions[str(entry)] = {
                "name": function.getName(),
                "prototype": function.getPrototypeString(False, False),
                "body_ranges": [[str(r.getMinAddress()), str(r.getMaxAddress())]
                                for r in function.getBody().getAddressRanges()],
                "references": references,
                "decompiled": str(code.getC()) if code else None,
            }
    finally:
        decompiler.dispose()

    # Independent sequential decoding through the early code and embedded data.
    # These rows are evidence only. Callers and branch targets determine entry boundaries.
    linear_decode = []
    address = at(BASE)
    while address.getOffset() <= SURVEY_END:
        try:
            instruction = pseudo.disassemble(address)
        except Exception:
            instruction = None
        if instruction is None:
            address = address.add(1)
        else:
            linear_decode.append(row(instruction))
            address = address.add(instruction.getLength())

    return {
        "functions": functions, "listing": instructions,
        "linear_decode": linear_decode, "encoded_far_transfers": dict(sorted(transfers.items())),
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--ghidra-install", type=Path, required=True)
    cli.add_argument("--java-home", type=Path, required=True)
    options = cli.parse_args()
    artifacts = artifacts_directory()
    image = pm25ld020_firmware_path().read_bytes()
    with open_saved_program(options.ghidra_install, options.java_home, artifacts) as program:
        identity = (str(program.getLanguageID()), program.getImageBase().getOffset(),
                    str(program.getExecutableSHA256()))
        if identity != ("x86:LE:16:Turbo186", BASE,
                        "3ef10551ba65d2f060e6bd3592276b1510cf98638ff63b5295151072bdc969d6"):
            raise ValueError(f"Unexpected Ghidra input {identity}")
        evidence = collect(program, image)
    (artifacts / "listing_evidence.json").write_text(
        json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Exported {len(evidence['functions'])} Ghidra entries")


if __name__ == "__main__":
    main()
