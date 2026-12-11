# Plan: Inventory Functions

## Experiment identity

- Group: `pegasus_appwithboot`
- Name: `inventory_functions`

## Objective

Inventory candidate function entries throughout the Pegasus application and
boot image for manual validation. Measure how often independently supported
entries use `ENTER` or `PUSH BP; MOV BP,SP` and have a reachable far return.

## Hypotheses and acceptance criteria

Treat prologues as candidate seeds. Compare them with decoded call targets,
startup entries, and the live Ghidra listing. Follow intraprocedural control
flow to returns and record alternate exits, candidate overlap, and indirect
transfers. Surface uncertain entries and distinguish coverage of the
reviewable set from coverage of the original firmware.

## Canonical inputs

`Pegasus_AppwithBootCode_0.60.21.40.bin`, 262,144 bytes, SHA-256
`15f27571fa01fd96b778f41127d6fb1f948607cc7ad56d7ca890808bda2e04a`.
Use the established application, stub, and boot code ranges and a read-only
snapshot of the current Ghidra function listing.

## Source experiment

`pegasus_appwithboot/2026-12-11_124800_trace_splitter_app_ff00`

## Copied helpers

- `helpers/project/`
- `helpers/ghidra/`

Review copied helper code and configuration schemas before use. Machine-local
INI files are intentionally not copied; create them from the adjacent example
files and keep them ignored.

## Scripts and execution order

1. Export paginated names and entries using Ghidra's read-only connector.
2. Run `inventory_functions.py` to decode the verified binary using an
   in-memory program. Expand direct call targets and validate candidate
   entries against decoded boundaries, known data, and reachable exits.
3. Check the artifacts and report how often the proposed forms occur.

## Environment requirements

Python 3.12, PyGhidra, Ghidra 12.1.4 with `x86:LE:16:Turbo186`, and Java 25.

## Expected outputs

`artifacts/ghidra_functions.json`, `artifacts/function_review.csv`,
`artifacts/inventory.json`, and `docs/result_interpretation.md`.
The review list is an experiment artifact. The active Ghidra program is
accessed using read-only tools.

