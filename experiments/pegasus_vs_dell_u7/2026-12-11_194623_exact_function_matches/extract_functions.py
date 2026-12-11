"""Analyze fresh Turbo186 images and export their function bodies and hashes."""

import hashlib
import json
from itertools import chain

from helpers.ghidra.program import IMAGE_BASE, LANGUAGE, open_program, start_ghidra
from helpers.project.paths import artifacts_directory, dell_firmware_path, pegasus_firmware_path


def seed_addresses(image):
    if not image.startswith(bytes.fromhex("b8 00 00 8e d0 8e d8 8e c0")):
        raise ValueError("application startup signature is absent")
    seeds = {0}
    for stub in (0x3DFC0, 0x3FFC0):
        if image[stub:stub + 9] != bytes.fromhex("b8 00 00 8e d8 c7 06 c0 c9"):
            continue
        jump = image[stub + 15:stub + 20]
        if jump[0] != 0xEA:
            raise ValueError(f"expected far jump in handoff at {stub:#x}")
        offset = int.from_bytes(jump[1:3], "little")
        segment = int.from_bytes(jump[3:], "little")
        target = (segment << 8) + offset - IMAGE_BASE
        if not 0 <= target < len(image):
            raise ValueError(f"handoff target outside the flash at {stub:#x}")
        seeds.update((stub, target))
    if 0x3E01E in seeds:
        for dispatch in range(0x3E000, 0x3E01E, 5):
            if image[dispatch] != 0xEA:
                raise ValueError(f"missing boot dispatch jump at {dispatch:#x}")
            seeds.add(dispatch)
    return sorted(seeds)


def export_body(function, image, program):
    body = function.getBody()
    space = program.getAddressFactory().getDefaultAddressSpace()
    entry = function.getEntryPoint()
    ranges = [
        [int(span.getMinAddress().getOffset()), int(span.getMaxAddress().getOffset()) + 1]
        for span in body.getAddressRanges()
    ]
    byte_count = sum(end - start for start, end in ranges)
    mapped = (
        entry.getAddressSpace() == space
        and all(span.getMinAddress().getAddressSpace() == space for span in body.getAddressRanges())
        and all(IMAGE_BASE <= start < end <= IMAGE_BASE + len(image) for start, end in ranges)
    )
    entry_address = int(entry.getOffset())
    instruction_bytes = sum(
        int(instruction.getLength())
        for instruction in program.getListing().getInstructions(body, True)
        if body.contains(instruction.getMaxAddress())
    )
    if not mapped or not byte_count or not IMAGE_BASE <= entry_address < IMAGE_BASE + len(image):
        status = "empty or outside mapped flash"
    elif not instruction_bytes:
        status = "no decoded instruction"
    else:
        status = "hashed"
    payload = b"".join(
        image[start - IMAGE_BASE:end - IMAGE_BASE] for start, end in ranges
    ) if status == "hashed" else None
    return {
        "name": str(function.getName()),
        "entry": entry_address,
        "entry_space": str(entry.getAddressSpace().getName()),
        "body_ranges": ranges,
        "body_bytes": byte_count,
        "instruction_bytes": instruction_bytes,
        "is_external": bool(function.isExternal()),
        "is_thunk": bool(function.isThunk()),
        "sha256": hashlib.sha256(payload).hexdigest() if payload is not None else None,
        "hash_status": status,
    }


def extract(label, path):
    from ghidra.program.flatapi import FlatProgramAPI

    image = path.read_bytes()
    sha256 = hashlib.sha256(image).hexdigest()
    seeds = seed_addresses(image)
    with open_program(path, sha256) as program:
        api = FlatProgramAPI(program)
        address = program.getAddressFactory().getDefaultAddressSpace().getAddress
        transaction = program.startTransaction("Fresh analysis and entry seeds")
        success = False
        try:
            seed_results = []
            for offset in seeds:
                seed = address(IMAGE_BASE + offset)
                api.disassemble(seed)
                api.createFunction(seed, None)
                seed_results.append({
                    "address": IMAGE_BASE + offset,
                    "defined": program.getFunctionManager().getFunctionAt(seed) is not None,
                })
            api.analyzeAll(program)
            success = True
        finally:
            program.endTransaction(transaction, success)
        functions = program.getFunctionManager()
        rows = [
            export_body(function, image, program)
            for function in chain(functions.getFunctions(True), functions.getExternalFunctions())
        ]
    return {
        "id": label,
        "file": path.name,
        "sha256": sha256,
        "size": len(image),
        "base": IMAGE_BASE,
        "language": LANGUAGE,
        "analysis": "fresh RAM import, default analyzers, image-specific verified startup seeds",
        "seeds": seed_results,
        "functions": rows,
    }


def main():
    inputs = (("pegasus", pegasus_firmware_path()), ("dell_u7", dell_firmware_path()))
    start_ghidra()
    for label, path in inputs:
        result = extract(label, path)
        output = artifacts_directory() / f"{label}_functions.json"
        output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"{label}: {len(result['functions'])} functions -> {output}", flush=True)


if __name__ == "__main__":
    main()
