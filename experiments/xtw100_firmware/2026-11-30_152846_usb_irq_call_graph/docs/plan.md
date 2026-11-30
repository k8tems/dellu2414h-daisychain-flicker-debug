# Plan: Usb Irq Call Graph

## Experiment identity

- Group: `xtw100_firmware`
- Name: `usb_irq_call_graph`

## Objective

Trace execution outward from the XTW100 firmware's `USB_LP_CAN_RX0` vector
target at `0x080006B6`, identify the functions it calls, and preserve a
machine-readable inventory of the handler and every directly or transitively
reachable function. For each function, record its address range, byte size,
recovered or inferred interface, call relationships, and referenced STM32F103
USB registers.

## Hypotheses and acceptance criteria

Hypothesis: the vector target is a USB interrupt dispatcher that reads and
acknowledges `USB_ISTR`, calls event-specific helpers, and dispatches endpoint
events through one or more indirect callback tables.

Acceptance criteria:

- recover the handler's complete reachable direct-call graph;
- preserve unresolved indirect calls as explicit call sites rather than
  silently guessing their targets;
- record entry address, body extent, byte size, interface, and confidence for
  the handler and each reachable function;
- identify USB peripheral register references by absolute address, register
  name, access type, and instruction site;
- record whether each important label comes from STM32 RM0008, the USB
  specification, observed firmware constants, Ghidra, or analyst inference;
- distinguish Ghidra-defined metadata from experiment inferences; and
- generate deterministic JSON evidence from the canonical firmware image.

## Canonical inputs

- `bin/xtw100/firmware/stm32f103c8t6/xtw100编程器固件.bin`
  - Size: 131072 bytes
  - SHA-256: `4A41014BCB542DFFF5FC09BDFEE01F5F61E72B8FBF3EF6EF872EDA75DE3F9BFB`

The input is resolved and validated by the experiment-local `helpers/project/`
package and is never modified or copied into the experiment.

## Source experiment

`xtw100_firmware/2026-11-29_225428_exploratory`

## Copied helpers

- `helpers/project/`
- `helpers/ghidra/`

Review copied helper code and configuration schemas before use. Machine-local
INI files are intentionally not copied; create them from the adjacent example
files and keep them ignored.

## Scripts and execution order

1. Run `uv run --no-project --with capstone python analyze_usb_irq.py` from
   this experiment directory.
2. Review `artifacts/usb_irq_call_graph.json` and
   `artifacts/usb_irq_call_graph.txt`.
3. Draft and review `docs/result_interpretation.md` from those artifacts.

## Environment requirements

- Python 3.12 or newer.
- Capstone 5.x, supplied reproducibly with `uv run --with capstone`.
- The canonical firmware path configured in ignored
  `helpers/project/config/paths.ini`.
- STM32F103 USB register definitions from ST RM0008, encoded with source notes
  in the analysis script.

## Expected outputs

- `artifacts/usb_irq_call_graph.json`: machine-readable source identity,
  analysis assumptions, function inventory, calls, unresolved indirect calls,
  and USB register references.
- `artifacts/usb_irq_call_graph.txt`: compact human-readable rendering of the
  same evidence for review.
- `docs/result_interpretation.md`: reviewable conclusions, limitations, and
  open questions based on the artifacts.

All generated reports, logs, extracted files, intermediate files, and
snapshots must be written under `artifacts/`.

