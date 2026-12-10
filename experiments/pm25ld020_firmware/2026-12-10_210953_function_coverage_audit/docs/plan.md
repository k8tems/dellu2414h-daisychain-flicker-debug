# Plan: Function Coverage Audit

## Experiment identity

- Group: `pm25ld020_firmware`
- Name: `function_coverage_audit`

## Objective

Find undefined bytes within and near annotated function bodies. Inventory unowned firmware and possible missing entries.

## Hypotheses and acceptance criteria

Report every initialized undefined byte inside a body, including one-byte holes. Report undefined, unowned holes between ranges of one body when the separation is at most 16 bytes by default. Record preceding fall-through where present. Search unowned undefined bytes through `0x42F185` for frame setup and consider listed call targets across the image regardless of gap size. Use pseudo-disassembly as corroboration. Candidates may include data, wrong instruction boundaries, and undecoded or computed flows.

## Canonical inputs

Canonical 262,144-byte PM25LD020 dump at base `0x400000` and its saved
Turbo186 Ghidra program. The scripts and helpers check the image identity
against SHA-256
`3ef10551ba65d2f060e6bd3592276b1510cf98638ff63b5295151072bdc969d6`.

## Source experiment

`pm25ld020_firmware/2026-12-09_213524_segments_4000_to_4004_functions`

## Copied helpers

- `helpers/project/`
- `helpers/ghidra/`

Review copied helper code and configuration schemas before use. Machine-local
INI files are intentionally not copied; create them from the adjacent example
files and keep them ignored.

## Scripts and execution order

1. Populate the local INI files from the copied schemas.
2. Run `audit_function_coverage.py --ghidra-install PATH --java-home PATH`. Review `undefined_function_gaps` and `missing_entry_candidates` in the report. The optional `--max-body-gap` and `--pattern-end` flags control the two heuristic scan limits.

## Environment requirements

Python with PyGhidra 3.2, Ghidra 12.1.4 with the local Turbo186 language,
and a compatible JDK. Open the saved program through the immutable loader.

## Expected outputs

Generated reports, logs, extracted files, intermediate files, and snapshots
must be written under `artifacts/`.
The audit report is `artifacts/function_coverage.json`.

