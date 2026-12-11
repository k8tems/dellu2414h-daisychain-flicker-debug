# Exact function matches between Pegasus and Dell U7

The fresh Turbo186 analysis found **28 shared body hashes**, comprising
**25 one-to-one matches** and **three repeated hash groups**. The comparison
reconstructed every eligible function body from the original image bytes
and checked byte equality for every shared hash.

| Image | Discovered | Hashed | Matched | % of hashed functions | % of hashed body bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pegasus 0.60.21.40 | 549 | 548 | 32 | 5.84% | 2.39% |
| Dell U7 | 412 | 412 | 31 | 7.52% | 3.03% |

The one excluded Pegasus record at `0x43F7DB` contains one byte and no
decoded instruction. Its address remains in the manifest. Body-byte
coverage sums each eligible function's body size. Regions are assigned
by entry address, and the full counts by region and size band are in the
[statistics](../artifacts/statistics.json).

## Validated examples

| Body bytes | Pegasus entry or entries | Dell U7 entry or entries | Review |
| ---: | --- | --- | --- |
| 266 | `0x42C335` | `0x40A437` | Entire contiguous bodies match, from the `ENTER` prologue through `LEAVE; RETF`. |
| 178 | `0x43784E` | `0x40F3D6` | Entire contiguous bodies match, also ending in `LEAVE; RETF`. |
| 28 | `0x400194`, `0x43E07E` | `0x40011C` | A far-return copy routine occurs in both the Pegasus app and bootloader and once in Dell U7. |
| 5 | `0x402033`, `0x4257B9`, `0x4292EF` | `0x4017DF`, `0x402050`, `0x409094`, `0x427850` | All copies contain `55 8B EC 5D CB`, a frame setup, teardown, and far return. |

The longer matches give concrete examples of shared bytes at relocated
addresses. Three repeated groups account for seven Pegasus entries and
six Dell entries. The one matched Pegasus bootloader entry belongs to the
repeated 28-byte group. A separate one-to-one match pairs the Pegasus
application handoff at `0x43DFC0` with the Dell handoff at `0x43FFC0`.

## Heatmap and scope

The [heatmap](../artifacts/match_heatmap.svg) plots the entry of each
matched function in one of 200 half-percent bins across its full
262,144-byte image. Two bands per image distinguish one-to-one matches
from repeated hashes. Bins show entry count, and their SVG titles list
the actual Ghidra addresses. The
[function manifest](../artifacts/function_manifest.csv) records every
discovered function with its entry, file offset, half-open body ranges,
hash, and match status. [Match groups](../artifacts/match_groups.json)
retain all counterparts for each shared hash.

These rates describe the fresh, startup-seeded Ghidra imports. The
previous live Pegasus inventory had 1,194 function entries, so the 549
found here leave a substantial coverage gap. Missing entries, different
body boundaries, and changed embedded addresses can all reduce the exact
match rate. Equal bytes can also have different effects when executed
with different segment or runtime state.
[Prior Pegasus inventory](../../../pegasus_appwithboot/2026-12-11_130232_inventory_functions/docs/result_interpretation.md)

## Pegasus FF00 reference count

The Pegasus image contains **213 confirmed immediate far-call sites to
40 distinct `FF00` target addresses**. The full-image scan matched
`9A <offset lo> <offset hi> 00 FF` and checked each site against the
incoming flow references in the active Turbo186 Ghidra listing for the
hash-verified Pegasus image. One extra raw hit at `0x421FF4` had no
matching flow reference and was excluded. `FF00:0063` accounts for
114 confirmed calls.

The app code area contains 174 sites to 32 targets. The bootloader code
contains 39 sites to 20 targets. Twelve target addresses occur in both.
This counts statically resolved immediate call targets. Indirect calls
and the implementations behind the entry addresses remain outside the
count. [Call sites and target offsets](../artifacts/pegasus_ff00_calls.csv)
