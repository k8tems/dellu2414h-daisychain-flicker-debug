# Plan: Trace Boot Ff00

## Experiment identity

- Group: `pegasus_appwithboot`
- Name: `trace_boot_ff00`

## Objective

Trace the external-flash Pegasus bootloader from the presumed handoff at
`0x43FFC0`. Locate the first reachable transfers through segment `FF00`
and look for writes or copies to their CPU destinations before first use.

## Hypotheses and acceptance criteria

Record each first transfer's target, path, and static instruction count.
Track branch and indirect-transfer uncertainty. For copy candidates report
the effective destination, source, and length where known. Test whether
the trace supports external-flash initialization of the FF00 code.

## Canonical inputs

`Pegasus_AppwithBootCode_0.60.21.40.bin`, 262,144 bytes, SHA-256
`15f27571fea01fd96b778f41127d6fb1f948607cc7ad56d7ca890808bda2e04a`.
The region experiment records its provenance, import base `0x400000`,
and the presumed boot handoff. The on-chip ROM bytes are unavailable.

## Source experiment

`pegasus_appwithboot/2026-12-11_120725_identify_regions`

## Copied helpers

- `helpers/project/`

Review copied helper code and configuration schemas before use. Machine-local
INI files are intentionally not copied; create them from the adjacent example
files and keep them ignored.

## Scripts and execution order

1. Run `trace_boot.py` to validate the configured image and decode it in an
   in-memory Ghidra Turbo186 program. Sweep for direct FF00 encodings and
   traverse boot control flow with matched calls and returns.
2. Run `audit_first_path.py` to check the branch decisions on the nominal
   image path and audit the copies and stores before the first call.

## Environment requirements

Python 3.12, PyGhidra, Ghidra 12.1.4 with `x86:LE:16:Turbo186`, and
Java 25. The open Ghidra program is used for corroboration only.

## Expected outputs

`artifacts/boot_trace.json`, `artifacts/first_path_audit.json`, and
`docs/result_interpretation.md`.

