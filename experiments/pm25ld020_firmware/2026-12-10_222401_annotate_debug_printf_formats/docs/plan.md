# Plan: Annotate Debug Printf Formats

## Experiment identity

- Group: `pm25ld020_firmware`
- Name: `annotate_debug_printf_formats`

## Objective

Find calls to the PM25LD020 diagnostic formatter at `FF00:0063`.
Recover their literal formats and add missing comments. Count both newly
annotated callsites and distinct Ghidra-defined owning functions.

## Hypotheses and acceptance criteria

Verify the call bytes and trace the format pointer along incoming paths.
Check each string in the canonical dump. Keep all existing comments and
report callsites outside defined functions separately.

## Canonical inputs

The canonical 262,144-byte `PM25LD020_C.bin` dump with SHA-256
`3ef10551ba65d2f060e6bd3592276b1510cf98638ff63b5295151072bdc969d6`
and its saved and open Turbo186 Ghidra program. The
[prior formatter inventory](../../2026-12-09_185406_ff00_call_interfaces/docs/result_interpretation.md)
identifies the formatter and its arguments.

## Source experiment

`pm25ld020_firmware/2026-12-10_214443_trace_interrupt_callback_pointers`

## Copied helpers

- `helpers/project/`
- `helpers/ghidra/`

Review copied helper code and configuration schemas before use. Machine-local
INI files are intentionally not copied; create them from the adjacent example
files and keep them ignored.

## Scripts and execution order

1. Run `audit_formats.py` with `--ghidra-install` and `--java-home`
   to capture `artifacts/before.json`.
2. Review branches with shared callsites and cases where the containing
   code segment must be identified from nearby code. Generate
   `artifacts/proposed_comments.json` with `review_formats.py propose`.
3. Apply reviewed changes to the open program with the Ghidra
   end-of-line comment tool. Rerun the audit with `--output after.json`
   and run `review_formats.py verify` to compare both snapshots.

## Environment requirements

Use Ghidra 12.1.4 with `x86:LE:16:Turbo186` and PyGhidra 3.2.0.
Configure machine-local paths with the copied helper examples.

## Expected outputs

Generated reports, logs, extracted files, intermediate files, and snapshots
must be written under `artifacts/`.

The verification report counts new comments and distinct defined functions
and lists any annotated callsite outside a defined function.

