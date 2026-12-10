"""Report undefined bytes near functions and possible missing Turbo186 entries."""

import argparse
import json
import struct
from collections import defaultdict
from pathlib import Path

from helpers.ghidra.project import open_saved_program
from helpers.project.paths import artifacts_directory, pm25ld020_firmware_path


BASE = 0x400000
DEFAULT_PATTERN_END = 0x42F185
PROLOGUES = (b"\x55\x8b\xec", b"\x55\x89\xe5")
PREFIXES = b"\x26\x2e\x36\x3e\x64\x65\x67"


def collect(program, image, max_body_gap, pattern_end):
    from ghidra.app.util import PseudoDisassembler
    from ghidra.program.model.address import AddressSet
    from ghidra.util.task import TaskMonitor

    listing = program.getListing()
    references = program.getReferenceManager()
    at = program.getAddressFactory().getDefaultAddressSpace().getAddress
    monitor = TaskMonitor.DUMMY
    initialized = program.getMemory().getLoadedAndInitializedAddressSet()
    firmware = initialized.intersect(AddressSet(at(BASE), at(BASE + len(image) - 1)))
    functions = list(program.getFunctionManager().getFunctions(True))
    undefined = listing.getUndefinedRanges(firmware, True, monitor)
    owners = AddressSet()
    for function in functions:
        owners.add(function.getBody())
    unowned = firmware.subtract(owners)
    gaps = []

    def record(function, ranges, kind):
        for gap in ranges.getAddressRanges():
            start = gap.getMinAddress()
            previous = listing.getInstructionBefore(start)
            gaps.append({
                "kind": kind,
                "function": function.getName(),
                "entry": str(function.getEntryPoint()),
                "start": str(start),
                "end": str(gap.getMaxAddress()),
                "size": gap.getLength(),
                "bytes": image[start.getOffset() - BASE:
                               min(gap.getMaxAddress().getOffset() + 1,
                                   start.getOffset() + 16) - BASE].hex(" "),
                "preceding_fallthrough": str(previous.getAddress())
                if previous and previous.getFallThrough() == start else None,
            })

    for function in functions:
        body = function.getBody().intersect(firmware)
        record(function, body.intersect(undefined), "inside_body")
        ranges = list(body.getAddressRanges())
        for left, right in zip(ranges, ranges[1:]):
            start = left.getMaxAddress()
            end = right.getMinAddress()
            if start.hasSameAddressSpace(end) and 1 < end.subtract(start) <= max_body_gap + 1:
                between = AddressSet(start.add(1), end.subtract(1))
                record(function, between.intersect(unowned).intersect(undefined), "between_body_ranges")

    calls = defaultdict(list)
    for instruction in listing.getInstructions(firmware, True):
        raw = bytes(instruction.getBytes())
        core = raw.lstrip(PREFIXES)
        if len(core) == 5 and core[0] == 0x9A:
            offset, segment = struct.unpack_from("<HH", raw, len(raw) - 4)
            target = at((segment << 8) + offset)
            if unowned.contains(target):
                calls[target].append({"site": str(instruction.getAddress()), "kind": "encoded_far_call"})
        elif instruction.getFlowType().isCall() and not instruction.getFlowType().isComputed():
            site = instruction.getAddress()
            for target in instruction.getDefaultFlows():
                if unowned.contains(target):
                    calls[target].append({
                        "site": str(site),
                        "kind": "listing_call_target",
                        "has_call_reference": any(
                            ref.getReferenceType().isCall() and ref.getToAddress() == target
                            for ref in references.getReferencesFrom(site)
                        ),
                    })

    patterns = {}
    for gap in unowned.intersect(undefined).getAddressRanges():
        start = gap.getMinAddress().getOffset()
        end = min(gap.getMaxAddress().getOffset(), pattern_end)
        for address in range(start, end + 1):
            index = address - BASE
            window = image[index:index + min(4, gap.getMaxAddress().getOffset() - address + 1)]
            if window.startswith(PROLOGUES):
                patterns[at(address)] = "push_bp_mov_bp_sp"
            elif len(window) == 4 and window[0] == 0xC8 and window[3] == 0:
                patterns[at(address)] = "enter_with_zero_nesting"

    pseudo = PseudoDisassembler(program)
    candidates = []
    for address in calls.keys() | patterns.keys():
        index = address.getOffset() - BASE
        raw = image[index:index + 16]
        instruction = listing.getInstructionAt(address)
        enclosing = listing.getInstructionContaining(address)
        unit = ("instruction_start" if instruction else "inside_instruction" if enclosing
                else "undefined" if undefined.contains(address) else "defined_data")
        repeats = 0
        if raw[0] in (0, 255):
            tail = image[index:]
            repeats = len(tail) - len(tail.lstrip(raw[:1]))
        upstream = calls.get(address, [])
        has_far_call = any(call["kind"] == "encoded_far_call" for call in upstream)
        # Check an unclaimed path without creating instructions or references.
        plausible = unit in ("instruction_start", "undefined") and repeats < 8 and bool(
            pseudo.checkValidSubroutine(address, True, True, False)
        )
        priority = (
            "conflicting_target" if repeats >= 8 or unit in ("defined_data", "inside_instruction")
            else "encoded_call" if has_far_call
            else "supported_candidate" if plausible or upstream
            else "pattern_only"
        )
        candidates.append({
            "address": str(address),
            "priority": priority,
            "listing_unit": unit,
            "bytes": raw.hex(" "),
            "fill_run": repeats,
            "prologue": patterns.get(address),
            "calls": upstream,
            "pseudo_valid_subroutine": plausible,
        })

    order = {name: i for i, name in enumerate(
        ("encoded_call", "supported_candidate", "pattern_only", "conflicting_target"))}
    candidates.sort(key=lambda row: (order[row["priority"]], row["address"]))
    gaps.sort(key=lambda row: (row["preceding_fallthrough"] is None, row["start"], row["entry"]))
    return {
        "language": str(program.getLanguageID()),
        "sha256": str(program.getExecutableSHA256()),
        "function_count": len(functions),
        "max_body_gap": max_body_gap,
        "pattern_scan_end": f"{pattern_end:08x}",
        "unowned_ranges": [
            [str(r.getMinAddress()), str(r.getMaxAddress())] for r in unowned.getAddressRanges()
        ],
        "undefined_function_gaps": gaps,
        "missing_entry_candidates": candidates,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ghidra-install", type=Path, required=True)
    parser.add_argument("--java-home", type=Path, required=True)
    parser.add_argument("--max-body-gap", type=int, default=16)
    parser.add_argument("--pattern-end", type=lambda value: int(value, 0), default=DEFAULT_PATTERN_END)
    options = parser.parse_args()
    artifacts = artifacts_directory()
    image = pm25ld020_firmware_path().read_bytes()
    if options.max_body_gap < 0 or not BASE <= options.pattern_end < BASE + len(image):
        parser.error("max body gap must be nonnegative and pattern end inside the image")
    with open_saved_program(options.ghidra_install, options.java_home, artifacts) as program:
        if (str(program.getLanguageID()), program.getImageBase().getOffset(),
            str(program.getExecutableSHA256())) != (
                "x86:LE:16:Turbo186", BASE,
                "3ef10551ba65d2f060e6bd3592276b1510cf98638ff63b5295151072bdc969d6",
        ):
            raise ValueError("Expected the canonical Turbo186 PM25LD020 Ghidra program")
        report = collect(program, image, options.max_body_gap, options.pattern_end)
    (artifacts / "function_coverage.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(f"{len(report['undefined_function_gaps'])} gaps, "
          f"{len(report['missing_entry_candidates'])} entry candidates")


if __name__ == "__main__":
    main()
