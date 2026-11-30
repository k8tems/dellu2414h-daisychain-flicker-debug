# Plan: Usb Rx Caller Dataflow Trace

## Experiment identity

- Group: `xtw100_firmware`
- Name: `usb_rx_caller_dataflow_trace`

## Objective

Inventory every direct call site and distinct caller of
`usb_copy_rx_pma_to_sram` at `0x080005EC`. For each caller, recover its
interface, address range, size, immediate callers, endpoint and destination
arguments, and the first meaningful downstream consumer of the copied SRAM
buffer. Interpret the resulting receive paths and corroborate them against the
earlier USB IRQ call-graph experiment.

## Hypotheses and acceptance criteria

Hypothesis: the direct callers separate into endpoint-zero control-transfer
staging, endpoint-four application-command parsing, and endpoint-two/five data
stream accumulation. The application command parser is expected downstream of
the endpoint-four path rather than independently embedded in every copy-helper
caller.

Acceptance criteria:

- enumerate all direct references and call sites to `0x080005EC`;
- deduplicate call sites into distinct caller functions;
- record each caller's Ghidra name, entry, body limits, byte size, recovered
  interface, direct callers, and direct callees;
- identify endpoint and SRAM destination arguments at each copy call site;
- follow each destination buffer until its first parser, accumulator, control
  transfer consumer, or unresolved boundary;
- preserve unresolved indirect calls without speculative targets;
- compare every traced function and edge with the prior USB IRQ graph; and
- produce machine-readable evidence plus a reviewable interpretation.

## Canonical inputs

- `bin/xtw100/firmware/stm32f103c8t6/xtw100编程器固件.bin`
  - Size: 131072 bytes
  - SHA-256: `4A41014BCB542DFFF5FC09BDFEE01F5F61E72B8FBF3EF6EF872EDA75DE3F9BFB`
- Prior graph evidence:
  `experiments/xtw100_firmware/2026-11-30_152846_usb_irq_call_graph/artifacts/usb_irq_call_graph.json`
- Prior PMA evidence:
  `experiments/xtw100_firmware/2026-11-30_171016_usb_pma_reference_trace/artifacts/usb_pma_reference_trace.json`

## Source experiment

`xtw100_firmware/2026-11-30_171016_usb_pma_reference_trace`

## Copied helpers

- `helpers/project/`
- `helpers/ghidra/`

Review copied helper code and configuration schemas before use. Machine-local
INI files are intentionally not copied; create them from the adjacent example
files and keep them ignored.

## Scripts and execution order

1. Query the matching open Ghidra program for xrefs, function metadata,
   decompilation, and one-level call relationships.
2. Review buffer uses and extend the forward trace only to the first meaningful
   consumer.
3. Run `analyze_usb_rx_callers.py` to validate the canonical input, verify the
   captured address relationships against prior artifacts, and generate
   deterministic JSON and text evidence.
4. Draft `docs/result_interpretation.md` from the generated evidence.

## Environment requirements

- Python 3.12 or newer.
- The canonical firmware path configured through the experiment-local
  `helpers/project/` package.
- An open Ghidra program matching the canonical SHA-256, imported as ARM
  little-endian Cortex code at `0x08000000`.

## Expected outputs

- `artifacts/usb_rx_caller_dataflow_trace.json`: source identity, call sites,
  function records, receive paths, data consumers, and prior-graph comparison.
- `artifacts/usb_rx_caller_dataflow_trace.txt`: compact review rendering.
- `docs/result_interpretation.md`: conclusions, limitations, and open
  questions based on the artifacts.

Generated reports, logs, extracted files, intermediate files, and snapshots
must be written under `artifacts/`.

