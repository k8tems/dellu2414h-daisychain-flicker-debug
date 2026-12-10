# Plan: Flash Tail Transfer Audit

## Experiment identity

- Group: `pm25ld020_firmware`
- Name: `flash_tail_transfer_audit`

## Objective

Inventory the direct transfers from the mapped image into `0x42F186–0x43FFFF` and record evidence about each source and destination.

## Hypotheses and acceptance criteria

Decode immediate 16:16 far operands using the Turbo186 mapping and compare
those targets with stored references. Inventory raw opcode matches,
noting when they overlap existing listing units. For listed relative
jumps, record flat displacement arithmetic, the listing's targets, and
flow overrides. Record target fill runs, function ownership, and nearby
flow evidence. Check `0x420080`, the tail boundary at `0x42F186`, and the
boot stub at `0x43FFC0`.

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
2. Run `audit_flash_tail.py --ghidra-install PATH --java-home PATH`. Review each transfer and the tail function entries in the report. The optional `--tail-start` flag accepts a hexadecimal lower bound.

## Environment requirements

Python with PyGhidra 3.2, Ghidra 12.1.4 with the local Turbo186 language,
and a compatible JDK. Open the saved program through the immutable loader.

## Expected outputs

Generated reports, logs, extracted files, intermediate files, and snapshots
must be written under `artifacts/`.
The audit report is `artifacts/flash_tail_transfers.json`.

