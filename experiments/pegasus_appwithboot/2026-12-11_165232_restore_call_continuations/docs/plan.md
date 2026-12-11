# Plan: Restore Call Continuations

## Experiment identity

- Group: `pegasus_appwithboot`
- Name: `restore_call_continuations`

## Objective

Find real Pegasus call instructions misclassified as terminators, using
the screenshot at `0x41FB55` as the example. Build a read-only review
snippet and a separate user-run repair script.

## Hypotheses and acceptance criteria

Match live references and raw bytes of direct calls to `FF00:0063`
with immediate caller stack cleanup. Detect actual `CALL_RETURN`
overrides on calls in a separate read-only live survey. Repair only
verified sites in the reviewed caller-cleanup batch. Keep other
call terminators visible for independent review.

## Canonical inputs

The verified 256 KiB `Pegasus_AppwithBootCode_0.60.21.40.bin`.
Use the open Ghidra program's references to `0xFF0063` and the user's
screenshot showing the override at `0x41FB55`.

## Source experiment

`pegasus_appwithboot/2026-12-11_163741_inventory_flow_overrides`

## Copied helpers

- `helpers/project/`

Review copied helper code and configuration schemas before use. Machine-local
INI files are intentionally not copied; create them from the adjacent example
files and keep them ignored.

## Scripts and execution order

1. Capture the live cross-references and example function listing.
2. Run `inventory_call_continuations.py` to corroborate the call bytes and
   immediately following stack cleanup in the raw image.
3. Prepare a paste-ready review snippet, read-only live override scanner,
   and separate repair script. Test review behavior and syntax-check the
   repair script without running it.

## Environment requirements

Python 3.12 for the offline inventory. PyGhidra in Ghidra's UI for the
live survey, navigation, and optional user-run apply script.

## Expected outputs

Raw cross-references and an address-sorted inventory under `artifacts/`,
the result interpretation and paste-ready navigation instructions under
`docs/`, and separate live survey and apply scripts.

