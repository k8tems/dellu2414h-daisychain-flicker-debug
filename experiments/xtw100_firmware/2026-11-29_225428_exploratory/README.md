# XTW100 firmware exploratory experiment

## Objective

Provide a reproducible workspace for exploratory analysis of the XTW100
STM32F103C8T6 firmware. The specific questions and methods will be recorded as
handlers and analysis scripts are migrated into this experiment.

## Hypotheses and acceptance criteria

Not defined yet.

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

No scripts have been added yet.

## Environment requirements

Not defined yet.

## Expected outputs

Generated reports, logs, extracted files, intermediate files, and snapshots
will be written under `artifacts/`.
