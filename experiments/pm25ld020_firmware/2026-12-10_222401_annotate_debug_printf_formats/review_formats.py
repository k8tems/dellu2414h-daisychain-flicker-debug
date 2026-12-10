"""Build and verify the reviewed set of debug_printf format comments."""

import argparse
import json
import re

from audit_formats import resolve
from helpers.project.paths import artifacts_directory, pm25ld020_firmware_path


FORMAT_LINE = re.compile(r"(?mi)^\s*Format:")
# The command-dispatch block is entered via CALLF 4040:047D at 0x404134.
# The version stub uses the adjacent library's 4057 code segment. Its
# CS:2D99 points to the complete build timestamp immediately before the stub.
REVIEWED_SEGMENTS = {
    "004044f2": 0x4040,
    "0040453f": 0x4040,
    "00404555": 0x4040,
    "0040456b": 0x4040,
    "00404685": 0x4040,
    "00404712": 0x4040,
    "004084c8": 0x4057,
}


def annotated(row):
    return any(FORMAT_LINE.search(comment) for comment in row["comments"].values())


def propose(before, image):
    proposals = []
    for row in before:
        site = row["site"]
        if annotated(row) or site not in REVIEWED_SEGMENTS or not row["decoded_call"]:
            continue
        matches = []
        for path in row["paths"]:
            candidates = resolve(image, path["pushes_reverse_order"], [REVIEWED_SEGMENTS[site]])
            if len(candidates) != 1 or candidates[0]["text"] is None:
                raise ValueError(f"Unresolved source at {site}")
            if candidates[0] not in matches:
                matches.append(candidates[0])
        if not matches:
            raise ValueError(f"No formats at {site}")
        strings = dict.fromkeys(match["text"] for match in matches)
        format_lines = "\n".join(f"Format: {json.dumps(value)}" for value in strings)
        existing = row["comments"].get("EOL")
        proposals.append({
            "site": site,
            "function": row["function"],
            "function_name": row["function_name"],
            "formats": matches,
            "eol_comment": f"{existing}\n{format_lines}" if existing else format_lines,
        })
    return proposals


def verify(before, after, proposals, receipts):
    expected_receipts = {row["site"]: row["eol_comment"] for row in proposals}
    actual_receipts = {row["address"]: row["comment"] for row in receipts
                       if row["comment_type"] == "EOL"}
    if actual_receipts != expected_receipts or len(receipts) != len(proposals):
        raise ValueError("Live Ghidra responses differ from the expected comments")
    current = {row["site"]: row for row in after}
    desired = {row["site"]: row for row in proposals}
    missing_from_saved = []
    for row in before:
        site = row["site"]
        expected = dict(row["comments"])
        if site in desired:
            expected["EOL"] = desired[site]["eol_comment"]
        if current[site]["comments"] != expected:
            if site in desired and current[site]["comments"] == row["comments"]:
                missing_from_saved.append(site)
            else:
                raise ValueError(f"Saved comments differ from the expected text at {site}")
        if current[site]["function"] != row["function"]:
            raise ValueError(f"Function ownership changed at {site}")
    function_entries = sorted({row["function"] for row in proposals if row["function"]})
    return {
        "decoded_formatter_calls": sum(row["decoded_call"] for row in before),
        "existing_format_comments": sum(annotated(row) for row in before),
        "added_callsite_comments": len(proposals),
        "additional_functions_annotated": len(function_entries),
        "saved_project_verified": not missing_from_saved,
        "added_comments_pending_save_verification": missing_from_saved,
        "additional_function_entries": function_entries,
        "added_callsites_outside_defined_functions": sum(not row["function"] for row in proposals),
        "remaining_decoded_calls_without_format_in_live_program": [
            row["site"] for row in before
            if row["decoded_call"] and not annotated(row) and row["site"] not in desired
        ],
        "added": proposals,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("propose", "verify"))
    args = parser.parse_args()
    directory = artifacts_directory()
    before = json.loads((directory / "before.json").read_text())
    proposals = propose(before, pm25ld020_firmware_path().read_bytes())
    if args.stage == "propose":
        result, name = proposals, "proposed_comments.json"
    else:
        after = json.loads((directory / "after.json").read_text())
        receipts = json.loads((directory / "applied_comments.json").read_text())
        result, name = verify(before, after, proposals, receipts), "annotation_summary.json"
    (directory / name).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
