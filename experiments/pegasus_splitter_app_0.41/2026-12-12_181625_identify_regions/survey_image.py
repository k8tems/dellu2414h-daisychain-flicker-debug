"""Measure byte regions and identify records in the Pegasus flash image."""

import argparse
from collections import Counter
import hashlib
import json
import math
import re
import struct

from helpers.project.paths import artifacts_directory, memory_inputs


EDID_HEADER = bytes.fromhex("00 FF FF FF FF FF FF 00")
FILL = re.compile(rb"\xFF{64,}|\x00{64,}")


def edid_candidates(image):
    for match in re.finditer(re.escape(EDID_HEADER), image):
        start = match.start()
        base = image[start:start + 128]
        checks = []
        extensions = base[126] if len(base) == 128 else None
        monitor_names = []
        if extensions is not None:
            for offset in range(54, 126, 18):
                descriptor = base[offset:offset + 18]
                if descriptor[:5] == b"\x00\x00\x00\xfc\x00":
                    name = descriptor[5:].split(b"\n", 1)[0].rstrip(b" \x00")
                    monitor_names.append(name.decode("ascii", errors="backslashreplace"))
            for index in range(extensions + 1):
                offset = start + 128 * index
                block = image[offset:offset + 128]
                checks.append({
                    "offset": offset,
                    "complete": len(block) == 128,
                    "checksum_ok": len(block) == 128 and sum(block) % 256 == 0,
                    "tag": block[0] if index and block else None,
                })
        yield {
            "offset": start,
            "extensions_declared": extensions,
            "monitor_names": monitor_names,
            "blocks": checks,
            "valid_checksums": bool(checks) and all(row["checksum_ok"] for row in checks),
        }


def kib_statistics(image):
    for start in range(0, len(image), 1024):
        page = image[start:start + 1024]
        counts = Counter(page)
        proportions = [count / len(page) for count in counts.values()]
        yield {
            "offset": start,
            "ff": counts[255],
            "zero": counts[0],
            "entropy_bits_per_byte": round(-sum(p * math.log2(p) for p in proportions), 5),
        }


def tail_jump_candidates(image, base):
    for offset in range(len(image) - 64, len(image) - 4):
        if image[offset] != 0xEA:
            continue
        displacement, segment = struct.unpack_from("<HH", image, offset + 1)
        target = (segment << 8) + displacement
        yield {
            "offset": offset,
            "segment": segment,
            "displacement": displacement,
            "target_address": target,
            "target_offset": target - base,
            "target_in_image": base <= target < base + len(image),
        }


def survey(path, base):
    image = path.read_bytes()
    return {
        "filename": path.name,
        "size": len(image),
        "sha256": hashlib.sha256(image).hexdigest(),
        "image_base": base,
        "fill_minimum_bytes": 64,
        "fill_runs": [
            {"start": m.start(), "end_exclusive": m.end(), "value": image[m.start()]}
            for m in FILL.finditer(image)
        ],
        "kib_statistics": list(kib_statistics(image)),
        "edid_candidates": list(edid_candidates(image)),
        "pegg_offsets": [m.start() for m in re.finditer(b"PEGG", image)],
        "tail_far_jump_candidates": list(tail_jump_candidates(image, base)),
        "identification_strings": [
            {"offset": match.start(), "text": match[0].decode("ascii")}
            for match in re.finditer(
                rb"(?:Pegasus|PEGASUS|IROM|Boot Code)[ -~]{0,80}", image
            )
        ],
        "first_64_bytes_hex": image[:64].hex(" "),
        "last_64_bytes_hex": image[-64:].hex(" "),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate the inputs only")
    args = parser.parse_args()
    inputs = list(memory_inputs())
    if args.check:
        for role, _, path in inputs:
            print(f"Size and SHA-256 verified for {role} ({path.name})")
        return
    report = {role: survey(path, base) for role, base, path in inputs}
    output = artifacts_directory() / "survey.json"
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {output.name}")


if __name__ == "__main__":
    main()
