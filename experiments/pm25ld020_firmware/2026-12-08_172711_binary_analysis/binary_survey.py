"""Record reproducible signature and layout observations without extracting files."""

import argparse
from collections import Counter, defaultdict
from itertools import groupby
import json
from math import log2
import re
import subprocess

from helpers.project import artifacts_directory, binwalk_path, pm25ld020_firmware_path


BLOCK_SIZE = 1024
MIN_FILL_SIZE = 64
MAGIC = {
    "ELF": bytes.fromhex("7f 45 4c 46"),
    "ZIP local header": bytes.fromhex("50 4b 03 04"),
    "gzip/deflate": bytes.fromhex("1f 8b 08"),
    "XZ": bytes.fromhex("fd 37 7a 58 5a 00"),
    "EDID base block": bytes.fromhex("00 ff ff ff ff ff ff 00"),
    "uImage": bytes.fromhex("27 05 19 56"),
    "Flattened device tree": bytes.fromhex("d0 0d fe ed"),
}
STRING_PATTERNS = {
    "ascii": rb"[\x20-\x7e]{6,}",
    "utf-16-le": rb"(?:[\x20-\x7e]\x00){6,}",
    "utf-16-be": rb"(?:\x00[\x20-\x7e]){6,}",
}
KEYWORDS = re.compile(r"DELL|U2414|STDP|MEGACHIPS|KINETIC|GPROBE|FIRMWARE|DISPLAYPORT", re.I)


def survey(data):
    blocks = defaultdict(list)
    windows = []
    for offset in range(0, len(data), BLOCK_SIZE):
        block = data[offset:offset + BLOCK_SIZE]
        blocks[block].append(offset)
        counts = Counter(block)
        probabilities = [count / len(block) for count in counts.values()]
        windows.append({
            "offset": offset,
            "shannon_entropy": round(-sum(p * log2(p) for p in probabilities), 4),
            "zero_bytes": counts[0],
            "ff_bytes": counts[255],
        })

    fill = []
    offset = 0
    for value, run in groupby(data):
        length = sum(1 for _ in run)
        if length >= MIN_FILL_SIZE:
            fill.append({"start": offset, "end_exclusive": offset + length, "byte": value})
        offset += length

    strings = []
    for encoding, pattern in STRING_PATTERNS.items():
        for match in re.finditer(pattern, data):
            value = match.group().decode(encoding)
            if KEYWORDS.search(value):
                strings.append({"offset": match.start(), "encoding": encoding, "text": value})

    boundaries = {0, len(data)}
    for run in fill:
        boundaries.update((run["start"], run["end_exclusive"]))
    return {
        "size": len(data),
        "windows": windows,
        "fill_runs": fill,
        "repeated_nonuniform_blocks": [
            offsets for block, offsets in blocks.items() if len(offsets) > 1 and len(set(block)) > 1
        ],
        "magic_offsets": {
            name: [match.start() for match in re.finditer(re.escape(magic), data)]
            for name, magic in MAGIC.items()
        },
        "keyword_strings": sorted(strings, key=lambda match: match["offset"]),
        "boundary_samples": [
            {
                "boundary": offset,
                "start": max(0, offset - 16),
                "hex": data[max(0, offset - 16):offset + 64].hex(" "),
            }
            for offset in sorted(boundaries)
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate inputs without scanning")
    args = parser.parse_args()
    firmware = pm25ld020_firmware_path()
    binwalk = binwalk_path()
    if args.check:
        print("Firmware size and both SHA-256 hashes verified.")
        return

    artifacts = artifacts_directory()
    scans = (
        ("binwalk_version", ["--version"]),
        ("binwalk_default", [str(firmware)]),
        ("binwalk_all_offsets", ["--search-all", str(firmware)]),
    )
    for name, options in scans:
        completed = subprocess.run(
            [str(binwalk), *options], cwd=artifacts, capture_output=True,
            text=True, encoding="utf-8", errors="replace", timeout=120,
        )
        output = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", completed.stdout + completed.stderr)
        output = output.replace(str(firmware), firmware.name)
        (artifacts / f"{name}.txt").write_text(output, encoding="utf-8")
        completed.check_returncode()

    report = survey(firmware.read_bytes())
    (artifacts / "survey.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
