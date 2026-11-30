# Plan: XTW100 firmware exploratory experiment

## Experiment identity

- Group: `xtw100_firmware`
- Name: `exploratory`

## Objective

Identify the target architecture of the XTW100 firmware from evidence in the
binary, while providing a reproducible workspace for subsequent exploratory
analysis and migrated handlers.

## Hypotheses and acceptance criteria

Hypothesis: the image targets the little-endian Arm Cortex-M3 core in an
STM32F103C8T6 and executes Thumb/Thumb-2 code from flash at `0x08000000`.

Acceptance criteria:

- identify a plausible initial stack pointer and reset vector;
- determine byte order and instruction-state evidence;
- identify a Cortex-M vector-table structure without relying solely on the
  source filename;
- state separately what the binary proves and what depends on provenance.

## Canonical inputs

- `bin/xtw100/firmware/stm32f103c8t6/xtw100编程器固件.bin`
  - Size: 131072 bytes
  - SHA-256: `4A41014BCB542DFFF5FC09BDFEE01F5F61E72B8FBF3EF6EF872EDA75DE3F9BFB`

Canonical inputs must be resolved through experiment-local configuration once
scripts are added; they must not be overwritten or copied into this directory.

## Source experiment

None. This is a new empty experiment. Provenance for migrated handlers must be
added here when they are introduced.

## Helpers

- `helpers/project/` resolves and validates the canonical XTW100 firmware and
  the experiment-local `artifacts/` directory.
- `helpers/ghidra/` contains migrated read-only PyGhidra utilities. Its
  previous-project provenance still needs to be recorded when known.

Machine-local values live in ignored `paths.ini` and `ghidra_projects.ini`
files; the adjacent example files document their schemas.

## Scripts and execution order

1. Run `uv run python analyze_architecture.py` from the experiment directory.
2. Review `artifacts/architecture_analysis.json`.
3. Draft and review `docs/result_interpretation.md` from the evidence.

## Environment requirements

- Python 3.12 or newer.
- No third-party Python dependencies are required by the architecture analysis.

## Expected outputs

- `artifacts/architecture_analysis.json`: machine-readable source identity,
  endianness tests, parsed vector table, conclusion, and evidence.
- `docs/result_interpretation.md`: post-experiment interpretation drafted from
  the evidence and revised through review.

All further generated reports, logs, extracted files, intermediate files, and
snapshots will also be written under `artifacts/`.
