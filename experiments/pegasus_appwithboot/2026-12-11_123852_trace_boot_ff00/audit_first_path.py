"""Validate the nominal first FF00 path and account for its writes."""

import json

from helpers.project.paths import artifacts_directory, pegasus_firmware_path


BASE = 0x400000
BSS_START = 0x0D02
INITIAL_SP = 0x8000
PRIMARY_MARKER = 0x43DFF0
FIRST_CALL = 0x43E18E


def bytes_at(image, address, size):
    return image[address - BASE:address - BASE + size]


def verify_bytes(image, address, sequence):
    expected = bytes.fromhex(sequence)
    if bytes_at(image, address, len(expected)) != expected:
        raise ValueError(f"Unexpected instruction bytes at {address:#x}")


def audit(image, trace):
    # These instructions establish the copy operands, stack setup, and
    # literal comparisons used in the manually audited path.
    evidence = {
        0x43FFC0: "b8 00 00 8e d8 c7 06 c0 c9 3a 04",
        0x43E01E: "b8 00 00 8e d0 8e d8 8e c0 bc 00 80",
        0x43E02A: "b8 f0 43 8e d8 be 00 00 bf 00 0d b9 02 0d 2b cf d1 e9 f3 a5",
        0x43E03E: "33 c0 bf 02 0d 8b cc 83 e9 01 2b cf d1 e9 e3 02 f3 ab",
        0x43E055: "fd b8 55 55 bf fe 7f b9 00 04 f3 ab fc",
        0x43E299: "c8 04 00 00 c7 46 fe 00 43 c7 46 fc f0 df ff 76 fe ff 76 fc 0e e8 68 fe",
        0x43E119: "c8 10 00 00 56 57 8d 46 f6 16 50 0e 68 08 01 b9 08 00",
        0x43E084: "c5 76 06 c4 7e 0a fc d1 e9 f3 a5 13 c9 f3 a4",
        0x43E130: "8b 56 08 8b 46 06 89 56 f4 89 46 f2",
        0x43E188: "6a 00 0e 68 12 01 9a 63 00 00 ff",
    }
    for address, sequence in evidence.items():
        verify_bytes(image, address, sequence)

    bss_words = (INITIAL_SP - 1 - BSS_START) >> 1
    if bss_words == 0:
        raise ValueError("Unexpected zero count for the startup clear")
    branches = [{
        "branch": 0x43E04C,
        "taken": False,
        "reason": f"CX is {bss_words:#x}",
    }]
    for index, compare in enumerate((0x43E14A, 0x43E150, 0x43E157, 0x43E15E)):
        size = 4 if index == 0 else 5
        immediate = bytes_at(image, compare + size - 1, 1)[0]
        actual = bytes_at(image, PRIMARY_MARKER + index, 1)[0]
        branches.append({
            "branch": compare + size,
            "taken": actual != immediate,
            "compared_address": PRIMARY_MARKER + index,
            "actual": actual,
            "immediate": immediate,
        })
    if any(branch["taken"] for branch in branches):
        raise ValueError("Expected the primary marker path")

    path = next(row["path"][:] for row in trace["stops"] if row["address"] == FIRST_CALL)
    after_count = path.index(0x43E04C) + 1
    path.insert(after_count, 0x43E04E)
    decoded = {row["address"]: row for row in trace["decoded"]}
    edges = {tuple(edge) for edge in trace["edges"]}
    if any(edge not in edges for edge in zip(path, path[1:])):
        raise ValueError("Audited path disagrees with decoded edges")
    seen_branches = [address for address in path if decoded[address]["is_conditional"]]
    if seen_branches != [branch["branch"] for branch in branches]:
        raise ValueError("Unexpected conditional transfer in the nominal path")
    for branch in branches:
        address = branch["branch"]
        if path[path.index(address) + 1] != decoded[address]["fallthrough"]:
            raise ValueError(f"Expected fallthrough at {address:#x}")

    # The near call is preceded by PUSH CS and the callee uses ENTER.
    # The first ENTER frame and two argument words precede that call.
    copy_caller_bp = INITIAL_SP - 4 - 2 - 4 - 4 - 2 - 2 - 2
    copy_dest = copy_caller_bp - 0xA
    copies = [
        {"site": 0x43E03C, "source": 0x43F000, "destination": 0x0D00, "bytes": 2},
        {"site": 0x43E04E, "destination": BSS_START, "bytes": bss_words * 2,
         "value": 0, "direction": "ascending if DF is clear at entry"},
        {"site": 0x43E05F, "destination": INITIAL_SP - 2, "bytes": 0x800,
         "value": 0x5555, "direction": "descending"},
        {"site": 0x43E08D, "source": 0x43E108, "destination": copy_dest, "bytes": 8},
        {"site": 0x43E091, "source": 0x43E110, "destination": copy_dest + 8, "bytes": 0},
    ]
    other_stores = {
        0x43FFC5: "DS is zero, destination 0000:C9C0",
        0x43E29D: "SS:BP stack frame",
        0x43E2A2: "SS:BP stack frame",
        0x43E136: "SS:BP stack frame",
        0x43E139: "SS:BP stack frame",
        0x43E140: "SS:BP stack frame",
        0x43E143: "SS:BP stack frame",
        0x43E179: "DS restored to zero, SI = BP - 0x0a",
        0x43E17C: "DS restored to zero, SI = BP - 0x0a",
        0x43E185: "SS:BP stack frame, DI is zero",
    }
    accounted = set(other_stores) | {copy["site"] for copy in copies}
    for address in path:
        row = decoded[address]
        if row["pcode_store_count"] and not row["mnemonic"].startswith(("PUSH", "ENTER", "CALL")):
            if address not in accounted:
                raise ValueError(f"Unaccounted non-stack store at {address:#x}")
    message_bytes = bytes_at(image, 0x43E112, 7)
    # Counterfactual for this image. If both reads fail on the first marker
    # byte, the zero-initialized candidate pointers remain zero and select
    # the fallback. The secondary region is outside the supplied image.
    retry = (0x43E196, 0x43E19B, 0x43E1A0, 0x43E1A3, 0x43E1A7)
    fallback = path[:path.index(0x43E14E) + 1] + [
        *retry, 0x43E147, 0x43E14A, 0x43E14E, *retry,
        0x43E1A9, 0x43E1AC, 0x43E1AF,
        0x43E1E9, 0x43E1EC, 0x43E1EF, 0x43E1F1, 0x43E1F4, 0x43E1F7, 0x43E1FD,
        0x43E1FF, 0x43E201, 0x43E203, 0x43E206, 0x43E21A, 0x43E21F,
        0x43E221, 0x43E222, 0x43E223, 0x43E224,
        0x43E2B1, 0x43E2B4, 0x43E2B6, 0x43E2B8, 0x43E2BA, 0x43E2BD,
        0x43E2E3, 0x43E2E5, 0x43E2E6, 0x43E06A, 0x43E06D, 0x43E073, 0x43E078,
        0x43EE44, 0x43EE45, 0x43EE47,
    ]
    if any(edge not in edges for edge in zip(fallback, fallback[1:])):
        raise ValueError("Fallback path disagrees with decoded edges")
    if any(bytes_at(image, 0x43E108, 8)) or decoded[fallback[-1]]["targets"] != [0xFF0084]:
        raise ValueError("Unexpected fallback initialization or destination")
    return {
        "entry": trace["entry"],
        "first_call": FIRST_CALL,
        "target": decoded[FIRST_CALL]["targets"][0],
        "instructions_before_call": len(path) - 1,
        "instructions_including_call": len(path),
        "count_rep_as_one_instruction": True,
        "nominal_path": [decoded[address] for address in path],
        "branch_evidence": branches,
        "copy_and_fill_operations": copies,
        "other_non_implicit_stack_stores": other_stores,
        "first_call_string_address": 0x43E112,
        "first_call_string": message_bytes.rstrip(b"\0").decode("ascii"),
        "hypothetical_both_first_marker_bytes_fail": {
            "first_call": fallback[-1],
            "target": 0xFF0084,
            "instructions_before_call": len(fallback) - 1,
            "instructions_including_call": len(fallback),
            "path": fallback,
        },
    }


def main():
    artifacts = artifacts_directory()
    trace = json.loads((artifacts / "boot_trace.json").read_text(encoding="utf-8"))
    image = pegasus_firmware_path().read_bytes()
    result = audit(image, trace)
    output = artifacts / "first_path_audit.json"
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {output.name}: {result['instructions_including_call']} instructions")


if __name__ == "__main__":
    main()
