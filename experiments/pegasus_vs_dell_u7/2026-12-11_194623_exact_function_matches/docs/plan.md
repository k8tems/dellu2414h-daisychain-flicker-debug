# Exact function matches between Pegasus and Dell U7

## Objective and hypothesis

Measure byte-identical function bodies in the Pegasus and Dell U7 flash
images and preserve their addresses for manual review. Shared implementation
may appear as matching functions at different relative flash positions.
Repeated short stubs may produce ambiguous matches. A low exact-match rate
can still be meaningful because rebuilds can change embedded addresses or
function boundaries.

## Inputs and environment

- Pegasus `Pegasus_AppwithBootCode_0.60.21.40.bin`, 262,144 bytes,
  SHA-256 `15f27571fea01fd96b778f41127d6fb1f948607cc7ad56d7ca890808bda2e04a`.
- Dell U7 `PM25LD020_C.bin`, 262,144 bytes, SHA-256
  `3ef10551ba65d2f060e6bd3592276b1510cf98638ff63b5295151072bdc969d6`.
- Use the repository Python environment, PyGhidra 3.2.0, and the local
  Ghidra 12.1.4 installation with `x86:LE:16:Turbo186`. Both images
  map at `0x400000`. Use fresh in-memory programs with the same default
  analyzer options. Validate the configured files by size and hash.
- The Ghidra helper and config schema originate from
  `pegasus_appwithboot/2026-12-11_173821_annotate_debug_printf_arguments`.
  The project helper and two-image schema come from
  `pegasus_appwithboot/2026-12-11_192912_search_ff00_0063`.
- Use the [Pegasus layout](../../../../docs/AI/dell_u2414h/firmware/pegasus_appwithboot/sections.md)
  and [Dell tail audit](../../../pm25ld020_firmware/2026-12-10_210953_flash_tail_transfer_audit/docs/result_interpretation.md)
  to select entry points from verified image structures.

## Phase 1. Extract, match, and validate

1. `extract_functions.py` seeds the application and verified handoff
   entries in each image, plus the Pegasus boot dispatch entries where
   present, and runs Ghidra auto-analysis. Export every discovered function,
   with name, entry, bounding addresses, and all inclusive/exclusive body
   ranges. For each mapped body, hash the raw bytes from its ranges in
   address order. Exclude gaps and record unmapped or empty bodies and
   any function records with no decoded instructions.
2. `compare_functions.py` writes a manifest of all functions and shared
   hash groups with all their addresses. Report counts of discovered,
   hashed, and matched functions, percentages per image, one-to-one and
   repeated groups, and coverage by body size and mapped region. Count
   each function once even if multiple functions share its hash.
3. Validate by rereading raw bytes at the exported addresses, checking
   lengths and accounting, and inspecting representative long and short
   matches for plausible Ghidra boundaries. Check whether repeated short
   stubs dominate. Proceed if these checks support the comparison.
   There is no minimum match percentage.

## Phase 2. Heatmap

If the validation supports the comparison, render two thin horizontal
strips of matching function entries, aligned to a common 0–100% scale
based on the complete flash image. Distinguish unique pairs from repeated
hash groups. Keep the actual addresses in the manifest and document the
scale and bins. Deliver a static heatmap for inspection alongside the
address manifest and numerical summary.

Generated files go in `artifacts/`. Record actual commands in
`docs/steps.md` and results in `docs/result_interpretation.md`.
