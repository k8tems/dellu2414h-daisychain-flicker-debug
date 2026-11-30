# Plan: Analyze Opcode 9 Handling

## Experiment identity

- Group: `xtw100_firmware`
- Name: `analyze_opcode_9_handling`

## Objective

Trace opcode `0x09` inside `recv_opcode_dispatcher` at `0x08001F20` from the
switch case through its direct and indirect callees. Identify how request
descriptor fields select detection behavior, which low-level operation reads
the target chip identity or capacity, and how the 64-byte response fields are
constructed.

## Hypotheses and acceptance criteria

Hypothesis: case 9 delegates through an algorithm- or variant-specific function
pointer and writes the detected identifier or capacity plus a result type into
the response buffer.

Acceptance criteria:

- prove the exact control-flow region implementing switch case `9`;
- recover the request and response fields used by that case;
- trace at least two call layers below `recv_opcode_dispatcher`;
- continue through wrappers and resolvable indirect dispatch until reaching
  the low-level hardware operation and response construction, with a maximum
  search depth of four layers unless evidence requires a documented extension;
- preserve every unresolved indirect call explicitly rather than guessing;
- record function addresses, body ranges, call sites, interfaces, and the
  evidence supporting each semantic interpretation;
- compare the recovered response layout with the desktop client's documented
  parsing of bytes `0..4`; and
- produce deterministic machine-readable evidence from the canonical image.

## Canonical inputs

- `bin/xtw100/firmware/stm32f103c8t6/xtw100编程器固件.bin`
  - Size: 131072 bytes
  - SHA-256: `4A41014BCB542DFFF5FC09BDFEE01F5F61E72B8FBF3EF6EF872EDA75DE3F9BFB`
- Prior receive-path evidence:
  `xtw100_firmware/2026-11-30_174439_usb_rx_caller_dataflow_trace/artifacts/usb_rx_caller_dataflow_trace.json`
- Prior transitive call graph:
  `xtw100_firmware/2026-11-30_152846_usb_irq_call_graph/artifacts/usb_irq_call_graph.json`

## Source experiment

`xtw100_firmware/2026-11-30_174439_usb_rx_caller_dataflow_trace`

## Copied helpers

- `helpers/project/`
- `helpers/ghidra/`

Review copied helper code and configuration schemas before use. Machine-local
INI files are intentionally not copied; create them from the adjacent example
files and keep them ignored.

## Scripts and execution order

1. Confirm that the open Ghidra program matches the canonical firmware hash.
2. Capture the dispatcher decompilation, disassembly, and one-level call graph.
3. Isolate switch case 9 and trace its resolved direct and indirect callees
   adaptively to the semantic leaves defined above.
4. Add an experiment-local analysis script that validates the canonical input
   and captured relationships, then generates deterministic JSON and text
   artifacts.
5. Review the artifacts and draft `docs/result_interpretation.md`.

## Environment requirements

- Python 3.12 or newer.
- The canonical firmware path configured through `helpers/project/`.
- An open Ghidra program matching the canonical SHA-256, imported as ARM
  little-endian Cortex code at `0x08000000`.

## Expected outputs

Generated reports, logs, extracted files, intermediate files, and snapshots
must be written under `artifacts/`.

- `artifacts/opcode_9_ghidra_snapshot.json`: captured program identity,
  dispatcher evidence, call sites, and traced function metadata.
- `artifacts/opcode_9_handling.json`: deterministic machine-readable analysis.
- `artifacts/opcode_9_handling.txt`: compact review rendering.
- `docs/result_interpretation.md`: conclusions, limitations, and open
  questions grounded in the artifacts.

