# Inventory functions in Pegasus Splitter App 0.41

## Objective

Find function-entry candidates from Turbo186 instruction patterns and
reachable returns. Prioritize candidates supported by decoded direct calls
and report the pattern's observed coverage against the live Ghidra listing.

## Sources and scope

- [Reference function experiment](../../../pegasus_appwithboot/2026-12-11_130232_inventory_functions/docs/result_interpretation.md)
  supplies the inventory script and `helpers/ghidra/` implementation.
- [0.41 region experiment](../../2026-12-12_181625_identify_regions/docs/result_interpretation.md)
  supplies the flash, low-memory and IROM inputs and the copied
  `helpers/project/` validation and path configuration. The expected
  sizes and SHA-256 values are fixed in the copied helper.
- The open `/Pegasus Splitter App 0.41` program supplies the live
  function baseline and approved executable ranges.

Scan the mapped app flash and IROM code ranges, including the handoff
and dispatch stubs. The initial low-memory vector slots supply corroborating
destinations. Use the established IROM version and timestamp range as
a data exclusion. Evaluate app and IROM results separately because the
dispatch stubs, interrupt entries, and compiler conventions may differ.

## Procedure and acceptance criteria

1. Snapshot the active program identity, memory map and all paginated
   Ghidra function names and entries.
2. Configure the ignored INI files from their examples for Python 3.12,
   PyGhidra, a Java 25 installation, and Ghidra 12.1.4 with
   `x86:LE:16:Turbo186`. Run `inventory_functions.py` against an isolated
   in-memory program. Scan for `ENTER` with nesting level 0 and
   `PUSH BP; MOV BP,SP`, walk reachable instructions, and identify
   `LEAVE; RETF` and `POP BP; RETF` respectively. Keep known dispatch
   entries, boundary conflicts and alternative returns visible.
3. Check CSV and JSON agreement, make read-only Ghidra spot checks on
   unlisted entries and their callers, and report candidates separately
   from existing functions and pattern-only hits.

## Outputs

`artifacts/ghidra_functions.json` records the baseline.
`artifacts/inventory.json` and `artifacts/function_review.csv` give the
full inventory, and `artifacts/ghidra_spot_checks.json` records sampled
queries. Record the findings in `docs/result_interpretation.md`. Use
read-only queries against the live program.
