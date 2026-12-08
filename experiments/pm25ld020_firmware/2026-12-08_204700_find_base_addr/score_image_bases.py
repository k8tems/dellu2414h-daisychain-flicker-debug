"""Score linear flash bases using the existing Ghidra exports and raw dump."""

from collections import Counter, defaultdict
import csv
import json
import struct

from helpers.project.paths import artifacts_directory, pm25ld020_firmware_path


def linear_address(segmented):
    segment, offset = (int(field, 16) for field in segmented.split(":"))
    return (segment << 4) + offset


def load_references(data, source):
    references = defaultdict(set)
    encoded_targets = []
    rejected = []
    with source.open(newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            origin = linear_address(row["addr"])
            segment, offset = int(row["segment"]), int(row["offset"])
            target = (segment << 4) + offset
            opcode = {"CALLF": 0x9A, "JMPF": 0xEA}[row["instr"].split()[0]]
            encoded = data[origin:origin + 5]
            if len(encoded) != 5 or encoded[0] != opcode:
                rejected.append(row)
                continue
            raw_offset, raw_segment = struct.unpack_from("<HH", encoded, 1)
            if ((raw_segment << 4) + raw_offset != target or
                    target != int(row["target"], 16)):
                rejected.append(row)
                continue
            references[target].add(origin)
            encoded_targets.append((origin, raw_segment, raw_offset))
    return references, rejected, encoded_targets


def summarize(base, targets, functions, data):
    offsets = {target: target - base for target in targets}
    matches = [offset for offset in offsets.values() if offset in functions]
    return {
        "base": base,
        "targets_in_dump": sum(0 <= offset < len(data) for offset in offsets.values()),
        "function_entry_matches": len(matches),
        "manual_or_switch_entry_matches": sum(
            not functions[offset].startswith("FUN_") for offset in matches
        ),
    }


def compare_segment_shifts(encoded_targets, functions, data):
    segment_base = 0x4000
    results = []
    for shift in (4, 8):
        base = segment_base << shift
        per_segment = defaultdict(Counter)
        in_image = matched = 0
        for _, segment, offset in encoded_targets:
            file_offset = (segment << shift) + offset - base
            stats = per_segment[f"{segment:04x}"]
            stats["references"] += 1
            if 0 <= file_offset < len(data):
                stats["in_image"] += 1
                in_image += 1
            if file_offset in functions:
                stats["entry_matches"] += 1
                matched += 1
        results.append({
            "shift": shift,
            "cpu_base": base,
            "in_image": in_image,
            "entry_matches": matched,
            "by_segment": dict(sorted(per_segment.items())),
        })
    return results


def startup_checks(data):
    base = 0x400000
    calls = []
    for origin in (0x3FFCF, 0x47, 0x14A2B, 0x1086, 0x3B5A):
        _, offset, segment = struct.unpack_from("<BHH", data, origin)
        address = (segment << 8) + offset
        target = address - base
        calls.append({
            "origin_file_offset": origin,
            "instruction_bytes": data[origin:origin + 5].hex(" "),
            "segment_offset": f"{segment:04x}:{offset:04x}",
            "cpu_address": address,
            "file_offset": target,
            "target_bytes": data[target:target + 16].hex(" "),
        })

    source_segment, = struct.unpack_from("<H", data, 0x0D)
    destination, limit = (struct.unpack_from("<H", data, offset)[0] for offset in (0x15, 0x18))
    source_address = source_segment << 8
    source_start = source_address - base
    source_end = source_start + limit - destination
    return {
        "sample_far_transfers": calls,
        "initialized_data": {
            "cpu_start": source_address,
            "file_start": source_start,
            "file_end_exclusive": source_end,
            "destination_start": destination,
            "destination_end_exclusive": limit,
            "following_ff_bytes": len(data[source_end:]) - len(data[source_end:].lstrip(b"\xff")),
        },
    }


def main():
    artifacts = artifacts_directory()
    data = pm25ld020_firmware_path().read_bytes()
    references, rejected, encoded_targets = load_references(data, artifacts / "instr_gap_df.csv")
    with (artifacts / "function_gap_df.csv").open(newline="", encoding="utf-8-sig") as stream:
        functions = {
            int(row["offset"]): row["name"]
            for row in csv.DictReader(stream)
            if 0 <= int(row["offset"]) < len(data)
        }

    scores = Counter(
        target - entry
        for target in references
        for entry in functions
        if 0 <= target - entry < 0x100000 and (target - entry) % 16 == 0
    )
    top = sorted(scores, key=lambda base: (-scores[base], base))[:16]
    bases = sorted(set(top) | {0, 0x20000, 0x30000, 0x40000, 0xC0000})
    per_window = {}
    for window in sorted({target >> 16 for target in references}):
        targets = [target for target in references if target >> 16 == window]
        per_window[hex(window << 16)] = {
            "unique_targets": len(targets),
            "candidates": [
                summarize(base, targets, functions, data) for base in bases
            ],
        }

    matches = [
        {"target": target, "file_offset": target - 0x40000,
         "function": functions[target - 0x40000], "callers": sorted(references[target])}
        for target in sorted(references) if target - 0x40000 in functions
    ]
    report = {
        "verified_export_rows": sum(map(len, references.values())),
        "rejected_rows": rejected,
        "exported_function_count": len(functions),
        "verified_unique_targets": len(references),
        "bases": sorted(
            (summarize(base, references, functions, data) for base in bases),
            key=lambda row: (-row["function_entry_matches"], row["base"]),
        ),
        "per_window": per_window,
        "matches_at_base_0x40000": matches,
        "segment_shift_comparison": compare_segment_shifts(encoded_targets, functions, data),
        "startup_checks": startup_checks(data),
    }
    (artifacts / "base_scores.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    for row in report["bases"][:8]:
        print(f"{row['base']:#07x}  {row['function_entry_matches']:4d} entry matches  "
              f"{row['targets_in_dump']:4d} in dump")
    for row in report["segment_shift_comparison"]:
        print(f"Shift {row['shift']}, base {row['cpu_base']:#08x}: "
              f"{row['entry_matches']} entry matches, {row['in_image']} in dump")


if __name__ == "__main__":
    main()
