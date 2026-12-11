# Plan: Identify Regions

## Experiment identity

- Group: `pegasus_appwithboot`
- Name: `identify_regions`

## Objective

Map the populated and fill regions in the 256 KiB Pegasus application image
and establish where the application, any EDID records, and the boot code lie.

## Hypotheses and acceptance criteria

Test whether a large mixed code/data region is followed by smaller occupied
regions separated by long runs of FF or 00. Report exact fill boundaries and
distinguish physical byte ranges from inferred functional regions. Validate
EDID signatures with block checksums and validate the boot handoff using
control flow. Leave unknown data unclassified.

## Canonical inputs

`Pegasus_AppwithBootCode_0.60.21.40.bin` is the raw input from the open Ghidra
program in the adjacent `pegasus_app_reverse` project. Expected size is
262,144 bytes and SHA-256 is
`15f27571fea01fd96b778f41127d6fb1f948607cc7ad56d7ca890808bda2e04a`.
Its acquisition source prior to that project is unrecorded.

## Source experiment

`pm25ld020_firmware/2026-12-10_222401_annotate_debug_printf_formats`

## Copied helpers

- `helpers/project/`

The copied path helper is scoped to Pegasus, with an ignored local INI for the
adjacent project path.

## Scripts and execution order

1. Run `survey_image.py --check` to validate the input.
2. Run `survey_image.py` to record fill runs, per-KiB statistics, EDID
   candidates, trailer signatures, and the tail stub's far jump.
3. Check Ghidra's read-only memory map, function entries, and selected
   references. Record the connector calls and responses. Compare them with the
   raw-byte findings before setting functional boundaries.

## Environment requirements

Python 3.12 with its standard library. Spot checks use the open Ghidra program
with the Turbo186 language and base address `0x400000`.

## Expected outputs

`artifacts/survey.json` and a Ghidra connector snapshot. The raw image stays
in its source project. The Ghidra checks are read-only.

