# Plan: Usb Pma Reference Trace

## Experiment identity

- Group: `xtw100_firmware`
- Name: `usb_pma_reference_trace`

## Objective

Locate every literal occurrence of the STM32F103 USB packet-memory base address
`0x40006000` in the canonical XTW100 firmware, identify the containing function,
and perform a shallow caller/callee and data-flow trace to determine how USB PMA
bytes are copied, read, or interpreted. Compare every identified function with
the reachable-function inventory preserved by the earlier USB IRQ call-graph
experiment.

## Hypotheses and acceptance criteria

Hypothesis: the literal is used by a low-level USB PMA copy helper reachable
from one or more endpoint callbacks in the USB IRQ graph, while application
packet interpretation occurs in callers after bytes are copied to ordinary
SRAM.

Acceptance criteria:

- search the complete mapped 64 KiB flash image for little-endian
  `0x40006000` and preserve all hit addresses;
- identify the function containing or referencing each hit and preserve its
  disassembly and decompiler output;
- trace direct callers and callees one level in each direction, extending only
  where necessary to explain the buffer flow;
- distinguish direct PMA access from endpoint-descriptor-derived offsets and
  higher-level parsing in ordinary SRAM;
- compare identified function entries against the prior experiment's
  machine-readable reachable-function inventory; and
- preserve machine-readable evidence and a reviewable interpretation.

## Canonical inputs

- `bin/xtw100/firmware/stm32f103c8t6/xtw100编程器固件.bin`
  - Size: 131072 bytes
  - SHA-256: `4A41014BCB542DFFF5FC09BDFEE01F5F61E72B8FBF3EF6EF872EDA75DE3F9BFB`
- Prior comparison evidence:
  `experiments/xtw100_firmware/2026-11-30_152846_usb_irq_call_graph/artifacts/usb_irq_call_graph.json`

## Source experiment

`xtw100_firmware/2026-11-30_152846_usb_irq_call_graph`

## Copied helpers

- `helpers/project/`
- `helpers/ghidra/`

Review copied helper code and configuration schemas before use. Machine-local
INI files are intentionally not copied; create them from the adjacent example
files and keep them ignored.

## Scripts and execution order

1. Run `analyze_usb_pma_reference.py` to validate the canonical input, search
   mapped flash for the encoded PMA base, and compare identified function
   addresses with the prior call-graph artifact.
2. Use Ghidra to recover the containing function, one-level callers/callees,
   disassembly, and decompiler output for each hit.
3. Preserve the combined evidence in
   `artifacts/usb_pma_reference_trace.json` and a compact text rendering.
4. Draft `docs/result_interpretation.md` from the preserved evidence.

## Environment requirements

- Python 3.12 or newer.
- The canonical firmware path resolved through the experiment-local
  `helpers/project/` package.
- The open Ghidra program must match the canonical firmware SHA-256 and use
  ARM little-endian Cortex language with flash mapped at `0x08000000`.

## Expected outputs

- `artifacts/usb_pma_reference_trace.json`: source identity, literal hits,
  recovered function metadata, shallow trace, and prior-graph membership.
- `artifacts/usb_pma_reference_trace.txt`: compact review rendering.
- `docs/result_interpretation.md`: conclusions, limitations, and open
  questions based on the artifacts.

Generated reports, logs, extracted files, intermediate files, and snapshots
must be written under `artifacts/`.

