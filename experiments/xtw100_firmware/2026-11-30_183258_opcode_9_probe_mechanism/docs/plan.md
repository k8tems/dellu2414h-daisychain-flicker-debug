# Plan: Opcode 9 Probe Mechanism

## Experiment identity

- Group: `xtw100_firmware`
- Name: `opcode_9_probe_mechanism`

## Objective

Determine how both opcode-9 probe families operate below the previously
identified wrapper functions. Recover the STM32 register configuration,
peripheral or GPIO signaling, chip-select and start/stop behavior,
transmit/receive mechanics, temporary buffer layout, and propagation of probe
results into the USB response buffer.

## Hypotheses and acceptance criteria

Hypotheses:

- the first probe uses the STM32 SPI1 peripheral to send status command `0x05`
  and identification command `0x9F` to the target chip, with GPIO-controlled
  chip select;
- the fallback probe implements a two-wire bus in software through GPIO
  set/reset and input registers rather than the STM32 I2C peripheral; and
- both paths use stack-local transfer buffers before copying semantic results
  into the response buffer supplied by `recv_opcode_dispatcher`.

Acceptance criteria:

- identify every STM32 peripheral and GPIO register directly used by the two
  opcode-9 probe paths;
- map observed addresses to RM0008 register names and state whether each
  mapping is direct evidence or analyst interpretation;
- recover first-probe initialization, chip selection, byte transfer, command
  framing, receive staging, and response copying;
- recover fallback start, stop, byte transmit, acknowledgement, byte receive,
  address framing, alias test, restoration, and capacity return behavior;
- distinguish hardware-peripheral actions from software bit-banging;
- preserve stack, SRAM, and response-buffer roles without inventing a single
  nonexistent "probe buffer";
- state unresolved pin-to-socket and electrical details explicitly; and
- produce deterministic JSON and text evidence from the canonical image.

## Canonical inputs

- `bin/xtw100/firmware/stm32f103c8t6/xtw100编程器固件.bin`
  - Size: 131072 bytes
  - SHA-256: `4A41014BCB542DFFF5FC09BDFEE01F5F61E72B8FBF3EF6EF872EDA75DE3F9BFB`
- Prior opcode-9 evidence:
  `xtw100_firmware/2026-11-30_180637_analyze_opcode_9_handling/artifacts/opcode_9_handling.json`

## Source experiment

`xtw100_firmware/2026-11-30_180637_analyze_opcode_9_handling`

## Copied helpers

- `helpers/project/`
- `helpers/ghidra/`

Review copied helper code and configuration schemas before use. Machine-local
INI files are intentionally not copied; create them from the adjacent example
files and keep them ignored.

## Scripts and execution order

1. Confirm the open Ghidra program against the canonical firmware hash.
2. Capture decompilation, disassembly, call relationships, literal addresses,
   and function metadata for both probe paths.
3. Correlate memory-mapped addresses with STM32F103 RM0008 register layouts.
4. Add an experiment-local analysis script that validates the input and prior
   evidence, then renders deterministic JSON and text artifacts.
5. Review the artifacts and draft `docs/result_interpretation.md`.

## Environment requirements

- Python 3.12 or newer.
- The canonical firmware path configured through `helpers/project/`.
- An open Ghidra program matching the canonical SHA-256, imported as ARM
  little-endian Cortex code at `0x08000000`.
- STM32F103 RM0008 peripheral and GPIO register definitions.

## Expected outputs

Generated reports, logs, extracted files, intermediate files, and snapshots
must be written under `artifacts/`.

- `artifacts/probe_mechanism_ghidra_snapshot.json`: captured program identity,
  function metadata, call sites, and memory-mapped addresses.
- `artifacts/opcode_9_probe_mechanism.json`: deterministic structured analysis.
- `artifacts/opcode_9_probe_mechanism.txt`: compact review rendering.
- `docs/result_interpretation.md`: evidence-backed conclusions, limitations,
  and open questions.

