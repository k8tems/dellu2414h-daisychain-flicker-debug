"""Corroborate FF00:0063 callsites and caller cleanup against the raw image."""

import json
import re

from helpers.project.paths import artifacts_directory, pegasus_firmware_path


BASE = 0x400000
CALL = b"\x9a\x63\x00\x00\xff"


def cleanup_at(image, offset):
    instruction = image[offset:offset + 4]
    if instruction.startswith(b"\x83\xc4") and len(instruction) >= 3:
        size, cleanup = 3, instruction[2]
    elif instruction.startswith(b"\x81\xc4") and len(instruction) == 4:
        size, cleanup = 4, int.from_bytes(instruction[2:4], "little")
    else:
        return None
    if not 0 < cleanup <= 0x7E or cleanup % 2:
        return None
    return cleanup, instruction[:size].hex(" ")


def main():
    artifacts = artifacts_directory()
    snapshot = json.loads((artifacts / "live_ff0063_references.json").read_text(encoding="utf-8"))
    image = pegasus_firmware_path().read_bytes()
    references = {
        int(item["from"], 16): item for item in snapshot["references"]["items"]
        if "CALL" in item["type"]
    }
    rows = []
    raw_sites = {BASE + match.start() for match in re.finditer(re.escape(CALL), image)}
    for site in sorted(raw_sites | references.keys()):
        ref = references.get(site)
        cleanup = cleanup_at(image, site - BASE + len(CALL)) if site in raw_sites else None
        rows.append({
            "site": site,
            "next_address": site + len(CALL),
            "listed_call_reference": ref is not None,
            "raw_call_bytes_match": site in raw_sites,
            "caller": ref.get("from_function") if ref else None,
            "cleanup_bytes": cleanup[1] if cleanup else None,
            "stack_cleanup": cleanup[0] if cleanup else None,
            "batch_candidate": bool(ref and cleanup),
        })
    output = artifacts / "continuation_inventory.json"
    output.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    print(f"Listed calls: {len(references)}; raw opcode matches: {len(raw_sites)}; "
          f"corroborated cleanup sites: {sum(row['batch_candidate'] for row in rows)}")


if __name__ == "__main__":
    main()
