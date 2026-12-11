"""Render a standalone SVG of exact-match entries on a normalized flash axis."""

import csv
import json
from collections import defaultdict
from html import escape

from helpers.project.paths import artifacts_directory


BINS = 200
AXIS_LEFT = 164
AXIS_WIDTH = 1000
STRIP_HEIGHT = 16
STYLES = (
    ("one_to_one", "One-to-one", "#e3edff", "#13479d"),
    ("repeated", "Repeated hash", "#ffe9ce", "#93400b"),
)
IMAGES = (("pegasus", "Pegasus 0.60.21.40"), ("dell_u7", "Dell U7"))


def collection(output):
    sizes = {
        label: json.loads((output / f"{label}_functions.json").read_text(encoding="utf-8"))["size"]
        for label, _ in IMAGES
    }
    bins = defaultdict(list)
    with (output / "function_manifest.csv").open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            kind = row["match_type"]
            if kind not in ("one_to_one", "repeated"):
                continue
            offset = int(row["file_offset"], 16)
            size = sizes[row["image"]]
            if not 0 <= offset < size:
                raise ValueError(f"matched entry outside flash: {row['entry']}")
            bins[row["image"], kind, offset * BINS // size].append(row["entry"])
    stats = json.loads((output / "statistics.json").read_text(encoding="utf-8"))
    for label, _ in IMAGES:
        for kind, *_ in STYLES:
            count = sum(len(entries) for (image, match_type, _), entries in bins.items()
                        if image == label and match_type == kind)
            if count != stats["images"][label][kind]:
                raise ValueError(f"heatmap count disagrees with statistics: {label}, {kind}")
    return bins


def mix(light, dark, intensity):
    left = bytes.fromhex(light[1:])
    right = bytes.fromhex(dark[1:])
    return "#" + bytes(round(a + (b - a) * intensity) for a, b in zip(left, right)).hex()


def render(bins):
    max_count = max(map(len, bins.values()), default=1)
    width = AXIS_WIDTH / BINS
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="248" viewBox="0 0 1200 248" role="img" aria-labelledby="title description">',
        '<title id="title">Byte-identical function entries by flash position</title>',
        '<desc id="description">Two flash images on the same percentage scale. Each image has a band for one-to-one matches and a band for repeated hash matches. Darker bins contain more entries.</desc>',
        '<rect width="1200" height="248" fill="#ffffff"/>',
        '<g font-family="system-ui, sans-serif" fill="#172634" font-size="13">',
        '<text x="24" y="31" font-size="20" font-weight="650">Byte-identical function entries</text>',
        '<text x="24" y="54" fill="#46566a">Fresh Turbo186 analysis · 0.5% of flash per bin</text>',
    ]
    for index, (label, title) in enumerate(IMAGES):
        top = 83 + index * 56
        lines.append(f'<text x="24" y="{top + 20}" font-weight="650">{escape(title)}</text>')
        for band, (kind, name, light, dark) in enumerate(STYLES):
            y = top + band * STRIP_HEIGHT
            lines.append(
                f'<rect x="{AXIS_LEFT}" y="{y}" width="{AXIS_WIDTH}" '
                f'height="{STRIP_HEIGHT - 1}" fill="#edf1f6"/>'
            )
            for i in range(BINS):
                addresses = bins.get((label, kind, i))
                if not addresses:
                    continue
                color = mix(light, dark, len(addresses) / max_count)
                x = AXIS_LEFT + i * width
                start, end = i * 100 / BINS, (i + 1) * 100 / BINS
                details = f"{title}, {name}, {start:g}–{end:g}%: {', '.join(addresses)}"
                lines.append(
                    f'<rect x="{x:g}" y="{y}" width="{width:g}" height="{STRIP_HEIGHT - 1}" '
                    f'fill="{color}"><title>{escape(details)}</title></rect>'
                )
    for pct in range(0, 101, 10):
        x = AXIS_LEFT + AXIS_WIDTH * pct / 100
        lines.append(f'<path d="M{x:g} 173v6" stroke="#627285"/>')
        lines.append(f'<text x="{x:g}" y="195" text-anchor="middle">{pct}%</text>')
    for index, (_, label, _, dark) in enumerate(STYLES):
        x = 24 + 150 * index
        lines.append(f'<rect x="{x}" y="217" width="13" height="13" fill="{dark}"/>')
        lines.append(f'<text x="{x + 20}" y="228">{escape(label)}</text>')
    lines.extend((
        f'<text x="324" y="228" fill="#46566a">Darker means more entries · maximum {max_count} per bin</text>',
        '</g>',
        '</svg>',
    ))
    return "\n".join(lines) + "\n"


def main():
    output = artifacts_directory()
    (output / "match_heatmap.svg").write_text(render(collection(output)), encoding="utf-8")


if __name__ == "__main__":
    main()
