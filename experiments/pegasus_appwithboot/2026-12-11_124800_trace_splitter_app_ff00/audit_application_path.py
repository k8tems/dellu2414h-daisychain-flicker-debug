"""Audit the first application FF00 transfer and the preceding stores."""

import json

from helpers.project.paths import artifacts_directory, pegasus_firmware_path


BASE = 0x400000
START = 0x400000
FIRST_CALL = 0x400424
APP_METADATA = (0x43A500, 0x43B39C)


def bytes_at(image, address, size):
    return image[address - BASE:address - BASE + size]


def audit(image, trace):
    instructions = {
        0x43DFC0: "b8 00 00 8e d8 c7 06 c0 c9 00 04",
        0x43DFCF: "ea 00 00 00 40",
        0x400000: "b8 00 00 8e d0 8e d8 8e c0 bc 00 80",
        0x40000C: "b8 91 43 8e d8 be 00 00 bf 00 0d b9 14 1f 2b cf d1 e9 f3 a5",
        0x400020: "33 c0 bf 14 1f 8b cc 83 e9 01 2b cf d1 e9 e3 02 f3 ab",
        0x400032: "b8 00 00 8e d8 fd b8 55 55 bf fe 7f b9 00 04 f3 ab fc",
        0x400047: "ea ad 02 03 40",
        0x4005B1: "a1 14 aa 0c 80 a3 14 aa a1 14 ba 0c 80 a3 14 ba 0e e8 56 fe",
        0x40041F: "be 00 60 6a 00 9a ad 63 00 ff",
    }
    for address, hex_bytes in instructions.items():
        expected = bytes.fromhex(hex_bytes)
        if bytes_at(image, address, len(expected)) != expected:
            raise ValueError(f"Unexpected startup bytes at {address:#x}")

    if trace["state_limit_reached"]:
        raise ValueError("Application CFG did not finish")
    if len(trace["stops"]) != 1 or trace["stops"][0]["reason"] != "direct_ff00":
        raise ValueError("Unexpected alternate startup exits")
    stop = trace["stops"][0]
    if (stop["address"], stop["target"]) != (FIRST_CALL, 0xFF63AD):
        raise ValueError("Unexpected first destination")
    decoded = {row["address"]: row for row in trace["decoded"]}
    path = stop["path"][:]
    if [address for address in path if decoded[address]["is_conditional"]] != [0x40002E]:
        raise ValueError("Unexpected conditional startup instructions")
    clear_words = (0x8000 - 1 - 0x1F14) >> 1
    if clear_words == 0:
        raise ValueError("Unexpected empty clear")
    path.insert(path.index(0x40002E) + 1, 0x400030)
    edges = {tuple(edge) for edge in trace["edges"]}
    if any(edge not in edges for edge in zip(path, path[1:])):
        raise ValueError("Audited path disagrees with the decoded graph")

    writes = [
        {"site": 0x43DFC5, "destination_start": 0xC9C0, "bytes": 2, "value": 0x0400},
        {"site": 0x40001E, "source_start": 0x439100, "destination_start": 0x0D00,
         "bytes": 0x1F14 - 0x0D00, "condition": "DF clear on entry"},
        {"site": 0x400030, "destination_start": 0x1F14, "bytes": clear_words * 2,
         "value": 0, "condition": "DF clear on entry"},
        {"site": 0x400041, "destination_start": 0x7800, "bytes": 0x800,
         "value": 0x5555, "condition": "STD; written downward from 0x7FFE"},
        {"site": 0x4005B6, "destination_start": 0xAA14, "bytes": 2,
         "operation": "word read-modify-write setting bit 7"},
        {"site": 0x4005BE, "destination_start": 0xBA14, "bytes": 2,
         "operation": "word read-modify-write setting bit 7"},
    ]
    for row in writes:
        row["destination_end_exclusive"] = row["destination_start"] + row["bytes"]
    non_stack_writes = [
        address for address in path
        if decoded[address]["pcode_store_count"]
        and not decoded[address]["mnemonic"].startswith(("PUSH", "CALL"))
    ]
    if non_stack_writes != [row["site"] for row in writes]:
        raise ValueError("Unexpected non-stack store")

    metadata_start, metadata_end = APP_METADATA
    version = b"Pegasus Splitter App 0.60.21.40\0"
    version_offset = bytes_at(image, metadata_start, metadata_end - metadata_start).find(version)
    if version_offset < 0:
        raise ValueError("Application version string missing")
    return {
        "entry": trace["entry"],
        "first_call": FIRST_CALL,
        "target": stop["target"],
        "instructions_before_call": len(path) - 1,
        "instructions_including_call": len(path),
        "instructions_including_call_from_app_start": len(path) - path.index(START),
        "count_rep_as_one_instruction": True,
        "clear_loop_branch": {"address": 0x40002E, "cx": clear_words, "taken": False},
        "path": [decoded[address] for address in path],
        "non_stack_writes": writes,
        "other_pre_call_state": {"si": 0x6000, "pushed_word": 0},
        "version_string_address": metadata_start + version_offset,
        "version_string": version[:-1].decode("ascii"),
    }


def main():
    artifacts = artifacts_directory()
    trace = json.loads((artifacts / "application_trace.json").read_text(encoding="utf-8"))
    image = pegasus_firmware_path().read_bytes()
    result = audit(image, trace)
    output = artifacts / "first_application_call.json"
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {output.name}: {result['instructions_including_call']} instructions")


if __name__ == "__main__":
    main()
