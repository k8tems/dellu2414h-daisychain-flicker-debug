"""Check the raw captures against the saved Ghidra observations."""

from collections import Counter
import json
import struct

from helpers.project.paths import artifacts_directory, memory_inputs


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    artifacts = artifacts_directory()
    captures = {
        role: (base, path.read_bytes()) for role, base, path in memory_inputs()
    }
    survey = json.loads((artifacts / "survey.json").read_text(encoding="utf-8"))
    snapshot = json.loads(
        (artifacts / "ghidra_snapshot.json").read_text(encoding="utf-8")
    )
    queries = {}
    for item in snapshot:
        queries.setdefault(item["method"], []).append(item["result"])
    program, = queries["get_program_info"]
    require(program["project_path"] == "/Pegasus Splitter App 0.41", "wrong Ghidra program")
    require(program["language_id"] == "x86:LE:16:Turbo186", "wrong address model")
    require(program["sha256"] == survey["application"]["sha256"], "application hash mismatch")
    segment_page, = queries["list_segments"]
    observed_ranges = {
        (int(item["start"], 16), int(item["end"], 16) + 1)
        for item in segment_page["items"] if item["initialized"]
    }
    require(
        observed_ranges == {(base, base + len(data)) for base, data in captures.values()},
        "initialized memory map mismatch",
    )

    def locate(address):
        for role, (base, data) in captures.items():
            if base <= address < base + len(data):
                return role, address - base, data
        raise ValueError(f"address {address:#x} lies outside the captures")

    matched_windows = Counter({role: 0 for role in captures})
    for sample in queries["read_memory"]:
        address = int(sample["address"], 16)
        role, offset, data = locate(address)
        size = sample["length"]
        require(
            not sample["gaps"] and bytes.fromhex(sample["hex"]) == data[offset:offset + size],
            f"Ghidra memory mismatch at {address:#x}",
        )
        matched_windows[role] += 1

    entries = [
        int(item["address"], 16)
        for page in queries["list_functions"]
        for item in page["items"]
    ]
    require(
        len(entries) == len(set(entries)) == program["function_count"],
        "incomplete or duplicated function inventory",
    )
    function_counts = Counter({role: 0 for role in captures})
    for address in entries:
        role, _, _ = locate(address)
        function_counts[role] += 1
    app_base, application = captures["application"]
    _, low = captures["low_memory"]
    rom_base, high = captures["high_memory"]

    startup = next(
        listing for listing in queries["disassemble_function"]
        if listing["items"][0]["address"] == "00400000"
    )
    for instruction in startup["items"]:
        _, offset, data = locate(int(instruction["address"], 16))
        encoded = bytes.fromhex(instruction["bytes"])
        require(encoded == data[offset:offset + len(encoded)], "startup bytes mismatch")

    require(
        application[0xC:0x20] == bytes.fromhex(
            "b8 f2 42 8e d8 be 00 00 bf 00 0d b9 40 1c 2b cf d1 e9 f3 a5"
        ),
        "startup copy operands changed",
    )
    source_offset = (0x42F2 << 8) - app_base
    ram_start, ram_end = 0xD00, 0x1C40
    copied = application[source_offset:source_offset + ram_end - ram_start]
    captured = low[ram_start:ram_end]
    edid_size = 128
    edid_offset = 0x5D
    require(
        copied[edid_offset:edid_offset + edid_size]
        == captured[edid_offset:edid_offset + edid_size],
        "flash and low-memory EDIDs differ",
    )

    jump_table = []
    for offset in range(0, len(high) - 2, 3):
        if high[offset] != 0xE9:
            break
        displacement, = struct.unpack_from("<h", high, offset + 1)
        target = (offset + 3 + displacement) & 0xFFFF
        jump_table.append({"address": rom_base + offset, "target": rom_base + target})

    initial_vectors = []
    for offset in range(0, 0x80, 4):
        displacement, segment = struct.unpack_from("<HH", low, offset)
        if displacement or segment:
            initial_vectors.append({
                "slot": offset // 4, "address": offset, "target": (segment << 8) + displacement
            })
    report = {
        "matched_ghidra_memory_windows": matched_windows,
        "function_entry_counts": function_counts,
        "highest_application_function_entry": max(
            address for address in entries if locate(address)[0] == "application"
        ),
        "startup_copy": {
            "source": app_base + source_offset,
            "source_end_exclusive": app_base + source_offset + len(copied),
            "destination": ram_start,
            "destination_end_exclusive": ram_end,
            "size": len(copied),
            "equal_bytes_in_low_capture": sum(
                expected == actual for expected, actual in zip(copied, captured, strict=True)
            ),
            "identical_edid_size": edid_size,
        },
        "high_memory_jump_table": jump_table,
        "low_memory_initial_vector_slots": initial_vectors,
    }
    output = artifacts / "cross_checks.json"
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {output.name}")


if __name__ == "__main__":
    main()
