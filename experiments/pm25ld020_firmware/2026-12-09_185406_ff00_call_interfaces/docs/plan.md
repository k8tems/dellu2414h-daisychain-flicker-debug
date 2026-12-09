# Plan for FF00 call interfaces

## Experiment identity

- Group: `pm25ld020_firmware`
- Name: `ff00_call_interfaces`

## Objective

Inventory transfers to `0xFF0000–0xFFFFFF` and infer each target's inputs,
outputs, and possible role from caller code.

## Hypotheses and acceptance criteria

Check all immediate far-call encodings against Ghidra. Distinguish calls from
jumps and byte matches in data. Trace local array writes and check whether an
array's address actually reaches a call. Compare callsites by target and verify
argument and return observations in assembly where possible.

## Canonical inputs

Canonical 262,144-byte PM25LD020 dump with SHA-256
`3ef10551ba65d2f060e6bd3592276b1510cf98638ff63b5295151072bdc969d6`.

## Source experiment

`pm25ld020_firmware/2026-12-08_204700_find_base_addr`

## Copied helpers

- `helpers/project/`

Review copied helper code and configuration schemas before use. Machine-local
INI files are intentionally not copied; create them from the adjacent example
files and keep them ignored.

## Scripts and execution order

1. Configure `helpers/project/config/paths.ini` from its example and run
   `scan_far_transfers.py` with the validated PM25LD020 input.
2. Query the open Ghidra program for references, caller disassembly,
   decompilation, and memory windows. Preserve the user-supplied listing
   search for comparison.
3. Configure `helpers/ghidra/config/ghidra_projects.ini` from its example
   and run `export_saved_listing.py --ghidra-install PATH --java-home PATH`
   against the saved Turbo186 project. The immutable export covers all
   reference destinations in the region and gives listing context around
   the sites lacking live cross-references.
4. Run `build_inventory.py` after reviewing the evidence and classifying
   byte-only candidates. Compare interfaces and evaluate the array
   hypothesis from the callers.

## Environment requirements

Python 3.12+, PyGhidra 3.2.0, a Java installation supported by Ghidra
12.1.4, and live Ghidra MCP. Use the Turbo186 import at base `0x400000`.
The Ghidra configuration helper and schema were copied from the
base-address experiment when the live MCP listing proved insufficient
to inspect instructions outside analyzed function bodies.

## Expected outputs

Generated reports, logs, extracted files, intermediate files, and snapshots
must be written under `artifacts/`.
Preserve candidate encodings, Ghidra evidence, and the target-by-target
interpretation.

