"""Combine the byte scan, Ghidra evidence, and reviewed instruction paths."""

import csv
import json
import struct
from collections import Counter

from helpers.project.paths import artifacts_directory, pm25ld020_firmware_path


# Direct callers recovered by reviewing instruction paths and local data.
RECOVERED_CALLS = {
    "004037da": "Three pushes, same 007B interface, stack cleanup at listing resumption",
    "004039bd": "Formatter call with CS:0518 and SI, rejoins conditional branch",
    "004044aa": "Command switch case 0 entry and CS:02F4 string",
    "004044c1": "Command switch case 1 entry and CS:032E string",
    "0040453f": "Command switch case 4, CS:0388 format and computed RX port",
    "00404555": "Command switch case 4, CS:039C format and computed link rate",
    "00404579": "Command switch case 5 and CS:03BB power-off message",
    "004045d5": "Command switch case 6 and CS:03CD power-on message",
    "004045ef": "Command switch case 6, repeated 0090 pointer pair and cleanup",
    "004045fd": "Command switch case 6, repeated 008D pointer pair and cleanup",
    "0040469b": "Command handler, CS:03E4 format and AX value",
    "004046b1": "Command handler, CS:03EA format and AX value",
    "00404724": "Command handler, CS:0408 format and AX address",
    "00404731": "Command handler, CS:0410 format and SI data",
    "00404743": "Command handler, CS:0418 format and AX action",
    "0040477d": "Command switch case 0C, CS:0422 format and AX address",
    "004147aa": "Three pushes in a decodable function ending in RETF",
    "0041e505": "CS: A7A2 diagnostic string, cleanup and subsequent far call",
    "0042b9f7": "Function prologue and explicit HDCP version string pointer",
    "0042ba05": "Second formatter call in same function followed by RETF",
}

OVERLAPS = {
    "004080e5": "Starts at displacement byte of EB 14 at 004080E4",
    "00408123": "Starts at ModR/M byte of F7 EA (IMUL DX) at 00408122",
    "004090f7": "Starts at displacement byte of E2 EA (LOOP) at 004090F6",
}


def main():
    artifacts = artifacts_directory()
    candidates = json.loads((artifacts / "immediate_candidates.json").read_text())
    saved = json.loads((artifacts / "saved_listing.json").read_text())
    live = json.loads((artifacts / "live_references.json").read_text())
    verified = {(row["from"], row["target"]) for row in live}
    with (artifacts / "user_listing_search.csv").open(newline="") as source:
        user_sites = {(row["site"], row["target"]) for row in csv.DictReader(source)}
    assert verified == user_sites == {
        (row["site"], row["target"]) for row in saved["references"]
        if row["type"] == "UNCONDITIONAL_CALL"
    }

    rows = []
    for row in candidates:
        site = row["site"]
        if (site, row["target"]) in verified:
            status, evidence = "ghidra", "Live xref, saved xref, and user listing search"
        elif site in RECOVERED_CALLS:
            status, evidence = "recovered", RECOVERED_CALLS[site]
        else:
            status, evidence = "overlap", OVERLAPS[site]
        rows.append({**row, "status": status, "evidence": evidence})

    assert verified == {
        (row["site"], row["target"]) for row in rows if row["status"] == "ghidra"
    }
    assert set(RECOVERED_CALLS) == {row["site"] for row in rows if row["status"] == "recovered"}
    assert set(OVERLAPS) == {row["site"] for row in rows if row["status"] == "overlap"}
    with (artifacts / "callsites.csv").open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    # Startup copies flash offset 0x2F200 to RAM 0000:0D00 before other code
    # runs. A direct DS displacement can be checked against this initial
    # snapshot, but the pointer may be changed by runtime code.
    image = pm25ld020_firmware_path().read_bytes()
    direct_slots = Counter()
    for call in saved["computed_calls"]:
        encoding = bytes.fromhex(call["bytes"])
        if encoding.startswith(b"\xff\x1e"):
            direct_slots[int.from_bytes(encoding[2:4], "little")] += 1
    slots = []
    for offset, count in sorted(direct_slots.items()):
        initial = None
        if 0x0D00 <= offset <= 0x1C3C:
            target_offset, segment = struct.unpack_from("<HH", image, 0x2F200 + offset - 0x0D00)
            initial = f"{segment:04x}:{target_offset:04x}"
        slots.append({"ds_offset": f"{offset:04x}", "callsites": count, "startup_pointer": initial})
    (artifacts / "indirect_slots.json").write_text(
        json.dumps(slots, indent=2) + "\n", encoding="utf-8"
    )
    print(dict(Counter(row["status"] for row in rows)))


if __name__ == "__main__":
    main()
