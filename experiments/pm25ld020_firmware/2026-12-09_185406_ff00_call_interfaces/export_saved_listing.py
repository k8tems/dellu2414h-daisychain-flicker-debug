"""Export reference destinations and caller code from the saved Ghidra project."""

import argparse
import json
from pathlib import Path

from helpers.ghidra.project import open_saved_program
from helpers.project.paths import artifacts_directory


def instruction_row(instruction):
    return {
        "address": str(instruction.getAddress()),
        "bytes": bytes(instruction.getBytes()).hex(" "),
        "assembly": str(instruction),
    }


def collect(program, candidates):
    from ghidra.app.util import PseudoDisassembler
    from ghidra.program.model.address import AddressSet
    from ghidra.program.model.scalar import Scalar

    space = program.getAddressFactory().getDefaultAddressSpace()
    region = AddressSet(space.getAddress(0xFF0000), space.getAddress(0xFFFFFF))
    refs = program.getReferenceManager()
    listing = program.getListing()
    functions = program.getFunctionManager()
    pseudo = PseudoDisassembler(program)
    sites = {space.getAddress(int(row["site"], 16)) for row in candidates}
    references = []
    for destination in refs.getReferenceDestinationIterator(region, True):
        for ref in refs.getReferencesTo(destination):
            source = ref.getFromAddress()
            references.append({
                "site": str(source),
                "target": str(destination),
                "type": str(ref.getReferenceType()),
                "reference_source": str(ref.getSource()),
            })
            sites.add(source)

    lower = program.getMinAddress().getOffset()
    upper = program.getMaxAddress().getOffset()
    contexts = {}
    for site in sorted(sites):
        if not lower <= site.getOffset() <= upper:
            continue
        containing = listing.getCodeUnitContaining(site)
        function = functions.getFunctionContaining(site)
        window = AddressSet(space.getAddress(max(lower, site.getOffset() - 42)),
                            space.getAddress(min(upper, site.getOffset() + 28)))
        rows = [instruction_row(i) for i in listing.getInstructions(window, True)]
        contexts[str(site)] = {
            "code_unit": str(containing) if containing else None,
            "code_unit_base": str(containing.getMinAddress()) if containing else None,
            "function": str(function.getEntryPoint()) if function else None,
            "saved_listing": rows,
        }
        if listing.getInstructionAt(site) is None:
            for start in range(-16, 1):
                path = []
                at = site.add(start)
                try:
                    while at.compareTo(site.add(12)) < 0:
                        instruction = pseudo.disassemble(at)
                        if instruction is None:
                            break
                        path.append(instruction_row(instruction))
                        at = at.add(instruction.getLength())
                except Exception:
                    continue
                if any(row["address"] == str(site) for row in path):
                    contexts[str(site)].setdefault("speculative_paths", []).append(path)
    computed_calls = []
    segment_literals = []
    for instruction in listing.getInstructions(True):
        flow = instruction.getFlowType()
        if flow.isCall() and flow.isComputed():
            computed_calls.append(instruction_row(instruction))
        for index in range(instruction.getNumOperands()):
            if any(isinstance(operand, Scalar) and operand.getUnsignedValue() == 0xFF00
                   for operand in instruction.getOpObjects(index)):
                segment_literals.append(instruction_row(instruction))
                break

    return {
        "references": references,
        "contexts": contexts,
        "computed_calls": computed_calls,
        "segment_literals": segment_literals,
    }


def main():
    options = argparse.ArgumentParser(description=__doc__)
    options.add_argument("--ghidra-install", type=Path, required=True)
    options.add_argument("--java-home", type=Path, required=True)
    args = options.parse_args()
    artifacts = artifacts_directory()
    candidates = json.loads((artifacts / "immediate_candidates.json").read_text())
    with open_saved_program(args.ghidra_install, args.java_home, artifacts) as program:
        if str(program.getLanguageID()) != "x86:LE:16:Turbo186":
            raise ValueError(f"Unexpected Ghidra language {program.getLanguageID()}")
        if program.getImageBase().getOffset() != 0x400000:
            raise ValueError(f"Unexpected image base {program.getImageBase()}")
        if str(program.getExecutableSHA256()) != (
            "3ef10551ba65d2f060e6bd3592276b1510cf98638ff63b5295151072bdc969d6"
        ):
            raise ValueError("Saved project firmware hash does not match the canonical input")
        result = collect(program, candidates)
    (artifacts / "saved_listing.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
