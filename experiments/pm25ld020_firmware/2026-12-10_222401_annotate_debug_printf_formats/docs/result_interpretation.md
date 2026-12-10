# Debug printf format comments

| Measure | Count |
| --- | ---: |
| Decoded calls to `FF00:0063` | 48 |
| Existing format comments preserved | 41 |
| New callsite comments accepted by Ghidra | 7 |
| New annotations within Ghidra-defined functions | 0 |
| New annotations outside defined functions | 7 |

The additions are at `0x4044F2`, `0x40453F`, `0x404555`,
`0x40456B`, `0x404685`, `0x404712`, and `0x4084C8`.
The callers in the `0x4044xx–0x4047xx` range are in the command
dispatcher entered as `4040:047D` by the far call at `0x404134`.
The shared calls at `0x4044F2` and `0x40456B` have comments for each
distinct format collected from their incoming branches.

The version stub at `0x4084C8` uses `PUSH CS` and offset `0x2D99`.
Segment `0x4057` is inferred from the surrounding library code and from
the full build timestamp at `0x408499`, immediately before the stub.
The stub lacks a saved owning function that could directly establish its
incoming segment.

The live Ghidra tool returned all seven requested comment values.
The subsequent disk read still showed the pre-edit snapshot, so
the changes need to be saved in Ghidra before disk verification.

[Annotation summary](../artifacts/annotation_summary.json) ·
[Live tool responses](../artifacts/applied_comments.json)
