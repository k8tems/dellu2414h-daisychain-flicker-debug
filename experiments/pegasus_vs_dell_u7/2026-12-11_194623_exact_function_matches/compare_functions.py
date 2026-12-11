"""Validate exported bodies against the flash images and compare exact hashes."""

import csv
import hashlib
import json
from collections import defaultdict

from helpers.project.paths import artifacts_directory, dell_firmware_path, pegasus_firmware_path


SIZE_BANDS = ("1–8", "9–16", "17–32", "33–64", "65–128", "129–256", "257+")


def size_band(size):
    for stop, band in zip((8, 16, 32, 64, 128, 256), SIZE_BANDS):
        if size <= stop:
            return band
    return SIZE_BANDS[-1]


def region(label, offset):
    if label == "pegasus":
        for start, end, name in (
            (0, 0x39092, "application code and embedded data"),
            (0x39100, 0x3A314, "application initialized data"),
            (0x3A500, 0x3B39C, "application and library data"),
            (0x3DFC0, 0x3E000, "application handoff"),
            (0x3E000, 0x3EF20, "bootloader code"),
            (0x3FFC0, 0x40000, "boot handoff"),
        ):
            if start <= offset < end:
                return name
        return "other flash"
    if offset < 0x2F186:
        return "application code and embedded data"
    if offset >= 0x3FFC0:
        return "application handoff"
    return "other flash"


def checked_image(label, path, output):
    expected = json.loads((output / f"{label}_functions.json").read_text(encoding="utf-8"))
    image = path.read_bytes()
    if expected["sha256"] != hashlib.sha256(image).hexdigest() or expected["size"] != len(image):
        raise ValueError(f"export and flash image disagree for {label}")
    base = expected["base"]
    rows = expected["functions"]
    entries = set()
    payloads = {}
    for row in rows:
        entry_id = (row["entry_space"], row["entry"])
        if entry_id in entries:
            raise ValueError(f"duplicate function entry in {label}: {entry_id}")
        entries.add(entry_id)
        ranges = row["body_ranges"]
        if sum(end - start for start, end in ranges) != row["body_bytes"]:
            raise ValueError(f"invalid body size in {label}: {entry_id}")
        row["image"] = label
        offset = row["entry"] - base
        if row["entry_space"] == "ram" and 0 <= offset < len(image):
            row.update(region=region(label, offset), file_offset=offset, position_pct=offset * 100 / len(image))
        else:
            row.update(region="unmapped", file_offset=None, position_pct=None)
        digest = row["sha256"]
        if digest is None:
            continue
        if row["file_offset"] is None or not any(start <= row["entry"] < end for start, end in ranges):
            raise ValueError(f"entry outside its mapped body in {label}: {entry_id}")
        previous_end = base
        for start, end in ranges:
            if not previous_end <= start < end <= base + len(image):
                raise ValueError(f"invalid body range in {label}: {entry_id}")
            previous_end = end
        contents = b"".join(image[start - base:end - base] for start, end in ranges)
        if hashlib.sha256(contents).hexdigest() != digest:
            raise ValueError(f"body hash disagrees with raw flash in {label}: {entry_id}")
        if payloads.setdefault(digest, contents) != contents:
            raise ValueError(f"unequal payloads share a hash in {label}: {entry_id}")
    return expected, payloads


def percentage(count, total):
    return round(count * 100 / total, 4) if total else None


def summarize(rows):
    hashed = [row for row in rows if row["sha256"]]
    matched = [row for row in hashed if row["match_type"] != "unmatched"]
    total_bytes = sum(row["body_bytes"] for row in hashed)
    match_bytes = sum(row["body_bytes"] for row in matched)
    return {
        "discovered": len(rows),
        "hashed": len(hashed),
        "unhashable": len(rows) - len(hashed),
        "matched": len(matched),
        "matched_pct_of_hashed": percentage(len(matched), len(hashed)),
        "matched_pct_of_discovered": percentage(len(matched), len(rows)),
        "one_to_one": sum(row["match_type"] == "one_to_one" for row in matched),
        "repeated": sum(row["match_type"] == "repeated" for row in matched),
        "hashed_body_bytes": total_bytes,
        "matched_body_bytes": match_bytes,
        "matched_pct_of_hashed_body_bytes": percentage(match_bytes, total_bytes),
        "hashed_bodies_with_non_instruction_bytes": sum(
            row["body_bytes"] != row["instruction_bytes"] for row in hashed
        ),
    }


def build_groups(first, second, first_payloads, second_payloads):
    index = defaultdict(lambda: defaultdict(list))
    for image in (first, second):
        for row in image["functions"]:
            if row["sha256"]:
                index[row["sha256"]][row["image"]].append(row)
    groups = []
    for digest, members in sorted(index.items()):
        left = members[first["id"]]
        right = members[second["id"]]
        kind = "unmatched"
        if left and right:
            if first_payloads[digest] != second_payloads[digest]:
                raise ValueError(f"cross-image byte mismatch for {digest}")
            kind = "one_to_one" if len(left) == len(right) == 1 else "repeated"
            groups.append({
                "sha256": digest,
                "body_bytes": len(first_payloads[digest]),
                "match_type": kind,
                "pegasus": [row["entry"] for row in left],
                "dell_u7": [row["entry"] for row in right],
            })
        for row in left:
            row.update(match_type=kind, counterpart_count=len(right))
        for row in right:
            row.update(match_type=kind, counterpart_count=len(left))
    for image in (first, second):
        for row in image["functions"]:
            if row["sha256"] is None:
                row.update(match_type="unhashable", counterpart_count=0)
    return groups


def breakdown(rows):
    metrics = summarize(rows)
    metrics["by_size_bytes"] = {
        band: summarize([row for row in rows if row["sha256"] and size_band(row["body_bytes"]) == band])
        for band in SIZE_BANDS
    }
    metrics["by_entry_region"] = {
        name: summarize([row for row in rows if row["region"] == name])
        for name in dict.fromkeys(row["region"] for row in rows)
    }
    return metrics


def manifest_rows(images):
    for image in images:
        for row in image["functions"]:
            ranges = row["body_ranges"]
            yield {
                **{key: row[key] for key in (
                    "image", "name", "region", "entry_space", "body_bytes", "instruction_bytes",
                    "is_external", "is_thunk", "sha256", "hash_status", "match_type",
                    "counterpart_count",
                )},
                "entry": f"{row['entry']:#08x}",
                "start": f"{ranges[0][0]:#08x}" if ranges else "",
                "end_exclusive": f"{ranges[-1][1]:#08x}" if ranges else "",
                "body_ranges_half_open": " ".join(f"{start:#08x}–{end:#08x}" for start, end in ranges),
                "file_offset": f"{row['file_offset']:#07x}" if row["file_offset"] is not None else "",
                "position_pct": f"{row['position_pct']:.7f}" if row["position_pct"] is not None else "",
            }


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    output = artifacts_directory()
    first, first_payloads = checked_image("pegasus", pegasus_firmware_path(), output)
    second, second_payloads = checked_image("dell_u7", dell_firmware_path(), output)
    images = (first, second)
    groups = build_groups(first, second, first_payloads, second_payloads)
    stats = {
        "shared_hashes": len(groups),
        "one_to_one_hashes": sum(group["match_type"] == "one_to_one" for group in groups),
        "repeated_hashes": sum(group["match_type"] == "repeated" for group in groups),
        "images": {image["id"]: breakdown(image["functions"]) for image in images},
    }
    write_json(output / "statistics.json", stats)
    write_json(output / "match_groups.json", groups)
    rows = list(manifest_rows(images))
    with (output / "function_manifest.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Validated {len(rows)} function records and {len(groups)} shared hashes.")


if __name__ == "__main__":
    main()
