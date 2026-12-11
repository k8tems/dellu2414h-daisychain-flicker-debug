# Plan: Trace Splitter App Ff00

## Experiment identity

- Group: `pegasus_appwithboot`
- Name: `trace_splitter_app_ff00`

## Objective

Trace the Pegasus Splitter App from `0x43DFC0` through its startup at
`0x400000` to the first reachable FF00 transfer. Compare its pre-call writes
and static path length with the prior boot trace.

## Hypotheses and acceptance criteria

Record transfer sites, branch conditions, path lengths, and pre-call copies
or other writes whose destination can be established. Account for any
paths blocked by indirect control flow or runtime state. Spot-check the
distinct version-and-table region at `0x43A500` for a connection to early startup.

## Canonical inputs

`Pegasus_AppwithBootCode_0.60.21.40.bin`, 262,144 bytes, SHA-256
`15f27571fa01fd96b778f41127d6fb1f948607cc7ad56d7ca890808bda2e04a`.
Use the prior Pegasus region map for the load base and application handoff.

## Source experiment

`pegasus_appwithboot/2026-12-11_123852_trace_boot_ff00`

## Copied helpers

- `helpers/project/`
- `helpers/ghidra/`

Review copied helper code and configuration schemas before use. Machine-local
INI files are intentionally not copied; create them from the adjacent example
files and keep them ignored.

## Scripts and execution order

Run `trace_app.py`, adapted from the previous boot trace. Then run
`audit_application_path.py` to validate the branch choice, instruction
count, and pre-call writes. Corroborate the call and version data with
read-only Ghidra queries.

## Environment requirements

Python 3.12, PyGhidra, Ghidra 12.1.4 with `x86:LE:16:Turbo186`, and Java 25.

## Expected outputs

`artifacts/application_trace.json`, focused path and write evidence, and
`docs/result_interpretation.md`.

