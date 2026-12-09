# Plan: Segments 4000 To 4004 Functions

## Experiment identity

- Group: `pm25ld020_firmware`
- Name: `segments_4000_to_4004_functions`

## Objective

Catalog routines associated with encoded Turbo186 segments `4000–4004`.

## Hypotheses and acceptance criteria

Use encoded far destinations and same-CS calls to establish segment
membership. Inventory entry points in the first five 256-byte base windows
as well so unassigned code is visible. For each included routine record an
interface, description, a standard-function equivalent where justified, and
confidence. Preserve evidence for any recovered entry or rejected candidate.

## Canonical inputs

Canonical PM25LD020 dump at base `0x400000`, 262,144 bytes, SHA-256
`3ef10551ba65d2f060e6bd3592276b1510cf98638ff63b5295151072bdc969d6`.
Saved Ghidra Turbo186 analysis, checked against the open program identity.

## Source experiment

`pm25ld020_firmware/2026-12-09_185406_ff00_call_interfaces`

## Copied helpers

- `helpers/project/`
- `helpers/ghidra/`

Review copied helper code and configuration schemas before use. Machine-local
INI files are intentionally not copied; create them from the adjacent example
files and keep them ignored.

## Scripts and execution order

1. Configure the two local INI files from the copied schemas.
2. Run `export_evidence.py --ghidra-install PATH --java-home PATH`.
3. Review byte encodings, caller setup, routine bodies and returns, and
   standard-function semantics. Write the curated JSON catalog.

## Environment requirements

Python 3.12+, PyGhidra, Ghidra 12.1.4 with the Turbo186 language, and Java.

## Expected outputs

Generated reports, logs, extracted files, intermediate files, and snapshots
must be written under `artifacts/`.
The requested deliverable is `artifacts/function_catalog.json`.

