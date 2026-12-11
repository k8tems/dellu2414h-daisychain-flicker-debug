# Plan: Inventory Flow Overrides

## Experiment identity

- Group: `pegasus_appwithboot`
- Name: `inventory_flow_overrides`

## Objective

Find Pegasus instructions where a Ghidra flow override could better
represent the inferred control flow. Produce an address list, a read-only
review script, and a separate user-run apply script.

## Hypotheses and acceptance criteria

Screen for direct jumps between known function entries or bodies. A
terminal jump to a separately callable function can warrant `CALL_RETURN`
when the source has restored its frame and caller/return evidence agrees
with the destination. Keep other cross-entry jumps visible for manual
review. Preserve startup and boot dispatch transfers as observed branches.

## Canonical inputs

`Pegasus_AppwithBootCode_0.60.21.40.bin`, SHA-256
`15f27571fa01fd96b778f41127d6fb1f948607cc7ad56d7ca890808bda2e04a`,
and a paginated read-only snapshot of the active Ghidra function list.

## Source experiment

`pegasus_appwithboot/2026-12-11_130232_inventory_functions`

## Copied helpers

- `helpers/project/`
- `helpers/ghidra/`

Review copied helper code and configuration schemas before use. Machine-local
INI files are intentionally not copied; create them from the adjacent example
files and keep them ignored.

## Scripts and execution order

1. Capture live names and entry addresses, then run
   `inventory_flow_overrides.py` against the verified raw image in a
   temporary Ghidra program.
2. Check promising jump sites against the live listing and write the review
   table and script. Prepare the separate apply script, validate its syntax
   and candidate rows statically, and leave it unrun.

## Environment requirements

Python 3.12, PyGhidra, Ghidra 12.1.4 with `x86:LE:16:Turbo186`, Java 25.

## Expected outputs

`artifacts/ghidra_functions.json`, `artifacts/flow_inventory.json`,
an address-sorted Markdown review list, and separate review and apply
scripts. The experiment does not change the active program.

