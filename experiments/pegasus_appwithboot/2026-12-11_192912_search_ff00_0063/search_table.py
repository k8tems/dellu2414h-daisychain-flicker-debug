"""Search raw flash images for a contiguous copy of low FF00 entry stubs."""

import hashlib
import json
import re
from collections import Counter

from helpers.project.paths import (
    artifacts_directory,
    dell_firmware_path,
    pegasus_firmware_path,
)


ANCHOR = 0x63
SLOTS = (
    0x60, ANCHOR, 0x66, 0x6C, 0x7B, 0x81, 0x84, 0x87, 0x8A, 0x8D,
    0x90, 0x93, 0x99, 0x9C, 0xA5, 0xA8, 0xAB, 0xB1,
)
PADDINGS = {0x00, 0x90, 0xCC, 0xFF}
REPORT_LIMIT = 15


def jump_positions(image, allow_padded_short):
    """Index each three-byte sequence that fits the chosen stub encoding."""
    return {
        pos: 3 if opcode == 0xE9 else 2
        for pos, opcode in enumerate(image[:-2])
        if opcode == 0xE9
        or (allow_padded_short and opcode == 0xEB and image[pos + 2] in PADDINGS)
    }


def candidate(image, jumps, base):
    slots = {}
    for slot in (0x0F, *SLOTS, 0x69):
        pos = base + slot
        length = jumps.get(pos)
        if length is None:
            continue
        displacement = int.from_bytes(image[pos + 1:pos + length], "little", signed=True)
        ip = (slot + length + displacement) & 0xFFFF
        destination = base + ip
        mapped = 0 <= destination < len(image)
        slots[f"{slot:04X}"] = {
            "file_offset": pos,
            "bytes": image[pos:pos + 3].hex(" "),
            "destination_ip": ip,
            "destination_file_offset": destination if mapped else None,
            "destination_prefix": image[destination:destination + 12].hex(" ") if mapped else None,
        }
    return {"assumed_segment_file_offset": base, "slots": slots}


def search(image, allow_padded_short):
    jumps = jump_positions(image, allow_padded_short)
    last_base = len(image) - (SLOTS[-1] + 3)
    scores = Counter(
        pos - slot
        for pos in jumps
        for slot in SLOTS
        if 0 <= pos - slot <= last_base
    )
    anchored = {base: score for base, score in scores.items() if base + ANCHOR in jumps}
    unanchored = {base: score for base, score in scores.items() if base + ANCHOR not in jumps}

    def summarize(group):
        ordered = sorted(group.items(), key=lambda pair: (-pair[1], pair[0]))
        return {
            "score_histogram": dict(sorted(Counter(group.values()).items())),
            "top_candidates": [
                {"matched_slots": score, **candidate(image, jumps, base)}
                for base, score in ordered[:REPORT_LIMIT]
            ],
        }

    return {
        "bases_tested": last_base + 1,
        "zero_match_bases": last_base + 1 - len(scores),
        "with_0063": summarize(anchored),
        "without_0063": summarize(unanchored),
    }


def survey(path):
    image = path.read_bytes()
    return {
        "file": path.name,
        "size": len(image),
        "sha256": hashlib.sha256(image).hexdigest(),
        "raw_call_0063_file_offsets": [
            match.start() for match in re.finditer(bytes.fromhex("9a 63 00 00 ff"), image)
        ],
        "e9_only": search(image, allow_padded_short=False),
        "e9_or_padded_eb": search(image, allow_padded_short=True),
    }


def main():
    report = {
        "anchor_offset": ANCHOR,
        "scored_slots": SLOTS,
        "allowed_eb_padding": sorted(PADDINGS),
        "images": [survey(path) for path in (pegasus_firmware_path(), dell_firmware_path())],
    }
    output = artifacts_directory() / "search.json"
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
