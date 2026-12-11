# FF00:0063 search results

Neither external image yielded a convincing contiguous table of three-byte
jump stubs backing `FF00:0063`. Both images contained the immediate
far-call byte sequence `9A 63 00 00 FF`. Those hits locate potential
callers in the images. The destination bytes at runtime remain unavailable.

| Input | Raw far-call signatures | Best match including `0063` | Best match excluding `0063` |
| --- | ---: | ---: | ---: |
| Pegasus 0.60.21.40 | 115 | 4 of 18 | 5 of 18 |
| Dell U7 `PM25LD020_C.bin` | 48 | 4 of 18 | 5 of 18 |

The scan tested 261,965 possible segment-zero file offsets per image
and per mode, requiring all 18 scored slots to fit in the input.
Allowing padded short jumps did not increase either maximum. Raw
signature counts can include byte sequences in data or inside another
instruction. [Search output](../artifacts/search.json)

## Strongest candidates

- **Pegasus.** The three four-hit candidates place the `0063` opcode at
  Ghidra addresses `0x428C49`, `0x42B14F`, and `0x431A6D`.
  The first two fall within the saved extents of
  `FUN_00428b7c` and `FUN_0042af65`. The third falls in the
  extent of an unconfirmed function candidate beginning at `0x431852`.
  The `0x42B14F` jump targets `0x42B213`, where the shown bytes
  read a stack local, restore the frame, and return far. This looks
  like a path to a function epilogue.
- **Dell U7.** A four-hit candidate at assumed segment-zero file offset
  `0x7F05` sends all four matched slots to the same file offset,
  `0x8263`. Its first seven bytes are `8A 46 FE 5F 5E C9 CB`,
  which read a byte from a stack local, restore registers and the
  frame, and return far. This also looks like branches to an epilogue.
- **Unanchored comparison.** Both images have arrangements in which
  four of the five jumps converge on a single file offset. These
  arrangements score higher while lacking a jump at the `0063` slot.
  That makes four coincident slot matches weak evidence for a table.

[Saved Pegasus function inventory](../../2026-12-11_130232_inventory_functions/artifacts/function_review.csv)

## Interpretation

The results weaken the hypothesis that either raw external image contains
a contiguous copy of the proposed table in one of the tested encodings.
Internal ROM remains plausible, especially given the call from the Pegasus
bootloader before it starts the app. The search cannot establish the
ROM mapping or exclude a different stub encoding or a runtime-only layout.
The bytes at `0xFF0063` and adjacent referenced slots would directly test
the entry layout and let us follow any jump to its handler.
