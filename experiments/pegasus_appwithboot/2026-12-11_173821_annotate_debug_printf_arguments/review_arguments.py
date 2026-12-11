"""Review inventory paths and generate matching pre- and EOL comments."""

import json
from collections import defaultdict

from helpers.project.paths import artifacts_directory, pegasus_firmware_path
from inventory_arguments import IMAGE_BASE, REGISTER, arguments_for_format, number, read_format


# Segment witnesses are the common readable pointer targets listed in
# segment_candidates.json. These ranges cover the diagnostic call groups,
# including detached switch cases, and carry weaker evidence than a CS trace.
LOCAL_SELECTORS = (
    (0x40260C, 0x40270F, 0x4024),
    (0x406648, 0x4069DD, 0x4065),
    (0x407257, 0x407F90, 0x406C),
    (0x4082E9, 0x408990, 0x407F),
    (0x40AA3A, 0x40AA3A, 0x40A9),
    (0x40B1F3, 0x40B4EE, 0x40AA),
    (0x41A78D, 0x41E0B4, 0x41A5),
    (0x433DCF, 0x4342A4, 0x433C),
)

REVIEWED_VALUES = {
    (0x4069DD, 0x0464): ("word ptr [BP+0x08]",),
    (0x4069DD, 0x0481): ("zero_extend8([BP+0x06])",),
}


def candidates_for_path(image, site, path, inferred):
    values = path["values"]
    if len(values) < 2 or (offset := number(values[0])) is None:
        return []
    candidates = [dict(item, basis="traced") for item in path["format_candidates"]
                  if item["format"] is not None]
    if candidates or values[1] != "CS":
        return candidates
    local = [cs for first, last, cs in LOCAL_SELECTORS if first <= site <= last]
    if local:
        selected, = local
        choices = [(selected, (selected << 8) + offset, read_format(image, (selected << 8) + offset))]
        basis = "diagnostic group"
    else:
        choices = sorted(set(inferred[(site, offset)]))
        basis = "unique printable candidate"
        if len(choices) != 1:
            return []
    return [{"address": f"{address:08x}", "segment": f"0x{cs:04X}", "format": fmt,
             "basis": basis, "string_arguments": []}
            for cs, address, fmt in choices if fmt is not None]


def parameter_values(site, path, candidate, count):
    values = [path["values"][0], candidate["segment"]]
    manual = REVIEWED_VALUES.get((site, int(values[0], 16)))
    if manual:
        return [*values, *manual]
    for (_, raw), value in zip(path["pushes"][2:], path["values"][2:], strict=True):
        if raw == value and REGISTER.fullmatch(value):
            values.append(f"value in {value} at push")
        else:
            values.append(value)
    if count is None:
        values.append("remaining stack words unverified")
    else:
        values.extend(["unknown"] * max(0, count - len(values)))
    return values


def propose(image, calls, inferred):
    records = []
    for call in calls:
        site = int(call["site"], 16)
        rows = {}
        unresolved = 0
        for path in call["paths"]:
            candidates = candidates_for_path(image, site, path, inferred)
            if len(candidates) != 1:
                unresolved += 1
                continue
            candidate, = candidates
            values = parameter_values(site, path, candidate, call["cleanup_words"])
            fmt = candidate["format"]
            extra = arguments_for_format(image, fmt, values[2:])
            rows[tuple(values), fmt] = dict(candidate, values=values, string_arguments=extra)
        paths = [rows[key] for key in sorted(rows)]
        reasons = []
        if not call["live_reference"] or not call["raw_encoding"]:
            reasons.append("requires a live direct reference with matching bytes")
        if not paths or unresolved or call["path_limit_reached"]:
            reasons.append("one or more format pointers need review")
        if any(path["basis"] == "unique printable candidate" for path in paths):
            reasons.append("selector has only a printable-string match")
        records.append({
            "site": call["site"], "wrapper_target": call["wrapper_target"],
            "paths": paths, "unresolved_paths": unresolved, "hold_reasons": reasons,
            "pre": "\n".join("(" + ", ".join(path["values"]) + ")" for path in paths),
            "eol": "\n".join(json.dumps(path["format"], ensure_ascii=True) for path in paths),
        })
    return records


def inferred_segments(image, calls):
    """List corroboration candidates; these are kept separate from traced CS."""
    selectors = set()
    for index, opcode in enumerate(image[:-4]):
        if opcode in (0x9a, 0xea):
            offset = int.from_bytes(image[index + 1:index + 3], "little")
            cs = int.from_bytes(image[index + 3:index + 5], "little")
            if 0 <= (cs << 8) + offset - IMAGE_BASE < len(image):
                selectors.add(cs)
    candidates = defaultdict(list)
    for call in calls:
        site = int(call["site"], 16)
        for path in call["paths"]:
            values = path["values"]
            if len(values) < 2 or values[1] != "CS" or (offset := number(values[0])) is None:
                continue
            for cs in sorted(selectors):
                address = (cs << 8) + offset
                if not 0 <= site - (cs << 8) < 0x10000:
                    continue
                fmt = read_format(image, address)
                if not fmt or len(fmt.strip()) < 4:
                    continue
                previous = image[address - IMAGE_BASE - 1]
                if previous not in (9, 10, 13) and not 32 <= previous <= 126:
                    candidates[(site, offset)].append((cs, address, fmt))
    return candidates


def main():
    directory = artifacts_directory()
    report = json.loads((directory / "argument_inventory.json").read_text(encoding="utf-8"))
    image = pegasus_firmware_path().read_bytes()
    inferred = inferred_segments(image, report["calls"])
    candidates = [{"site": f"{site:08x}", "offset": f"{offset:04x}",
                   "choices": [{"segment": f"{cs:04x}", "address": f"{address:08x}", "format": fmt}
                               for cs, address, fmt in choices]}
                  for (site, offset), choices in sorted(inferred.items())]
    (directory / "segment_candidates.json").write_text(json.dumps(candidates, indent=2) + "\n", encoding="utf-8")
    records = propose(image, report["calls"], inferred)
    (directory / "comment_review.json").write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
    direct = [row for row in records if not row["wrapper_target"]]
    print(f"{len(direct)} direct candidates, {sum(not row['hold_reasons'] for row in direct)} ready for annotation")


if __name__ == "__main__":
    main()
