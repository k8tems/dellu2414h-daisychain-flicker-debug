"""Find immediate transfer encodings to the high 64 KiB of Turbo186."""

import json
import struct

from helpers.project.paths import artifacts_directory, pm25ld020_firmware_path

IMAGE_BASE = 0x400000
REGION_START = 0xFF0000
REGION_END = 0xFFFFFF
OPCODES = {0x9A: "CALLF", 0xEA: "JMPF"}


def main() -> None:
    image = pm25ld020_firmware_path().read_bytes()
    candidates = []
    for position, opcode in enumerate(image[:-4]):
        if opcode not in OPCODES:
            continue
        offset, segment = struct.unpack_from("<HH", image, position + 1)
        target = ((segment << 8) + offset) & 0xFFFFFF
        if REGION_START <= target <= REGION_END:
            candidates.append({
                "site": f"{IMAGE_BASE + position:08x}",
                "bytes": image[position:position + 5].hex(" "),
                "kind": OPCODES[opcode],
                "segment": f"{segment:04x}",
                "offset": f"{offset:04x}",
                "target": f"{target:08x}",
            })
    output = artifacts_directory() / "immediate_candidates.json"
    output.write_text(json.dumps(candidates, indent=2) + "\n", encoding="utf-8")
    print(f"{len(candidates)} byte candidates for {len({row['target'] for row in candidates})} targets")


if __name__ == "__main__":
    main()
