# Project structure

Read this document before planning, creating, or modifying an experiment.
This repository is an evidence-driven investigation of Dell U2414H flickering
with DisplayPort 1.2 and MST daisy-chaining enabled. Its structure separates
canonical inputs, captured datasets, reproducible experiments, and accumulated
technical documentation.

## Repository layout

```text
README.md                  # human-authored; AI edits require an explicit request
AGENTS.md
docs/
└─ AI/                     # AI-maintained documentation
bin/                       # local binary inputs; payloads are ignored by Git
datasets/                  # canonical captures and collected observations
experiments/               # self-contained, reproducible investigations
pyproject.toml
uv.lock
```

Do not create a repository-level `src/<project_name>/` package merely to hold
experiment code. The repository is an experimental workspace, not currently
an installable Python package. Reconsider shared packaging only when a stable,
genuinely shared application or library exists.

## Canonical binary inputs

Use `bin/` for locally held firmware images, executables, installers, and other
binary research inputs:

```text
bin/
├─ dell_u2414h/
│  └─ firmware/
│     └─ a25l040a/
│        ├─ README.md
│        └─ original/
└─ xtw100/
   ├─ firmware/
   │  └─ stm32f103c8t6/
   │     ├─ README.md
   │     └─ original/
   └─ desktop_client/
      ├─ README.md
      └─ original/
```

Binary payloads under `bin/` must remain ignored by Git for intellectual-
property reasons. The directory layout itself may be documented. Track the
per-target `README.md` files when the ignore rules permit it; each should record
the original filename, source or acquisition method, acquisition date, size,
SHA-256, claimed device or version, and transformations. Files under
`original/` are canonical byte-for-byte inputs and must not be modified.

Store patched, extracted, rebased, or otherwise derived binaries under the
producing experiment's `artifacts/` directory. Record the canonical input and
transformation used to produce them.

## Datasets

Use `datasets/` for canonical evidence captured from hardware, the operating
system, or diagnostic tools. Keep related flickering evidence together by
capture time and format. Keep XTW100 USB captures as timestamped files with a
shared README describing capture setup and purpose.

```text
datasets/
├─ flickering/
│  └─ YYYY-MM-DD_HHMMSS/
│     ├─ etw/
│     ├─ event_logs/
│     └─ recordings/
├─ mst/
│  └─ YYYY-MM-DD_HHMMSS/
└─ xtw100_usb/
   ├─ README.md
   └─ YYYY-MM-DD_HHMMSS_description.pcapng
```

Experiments reference canonical dataset files rather than silently duplicating
them. Experiment-generated conversions and subsets belong in `artifacts/` and
must identify their source dataset.

## Reproducibility over deduplication

Each experiment is a historical unit. Preserve the exact scripts, helper code,
configuration schema, inputs, outputs, and execution order used for it. Copy
the relevant helpers from the most recent compatible experiment, then allow
the new copies to evolve independently. Do not import helpers at runtime from
another experiment or retroactively synchronize copied helpers across old
experiments.

Small amounts of intentional duplication are preferable to making a completed
experiment depend on mutable shared code.

## Experiment layout

Create new experiments using local time and a sortable timestamp:

```text
experiments/
└─ YYYY-MM-DD_HHMMSS_experiment_name/
   ├─ README.md
   ├─ main.py                       # optional
   ├─ role_or_stage_script.py       # optional
   ├─ helpers/
   │  ├─ __init__.py
   │  ├─ project/
   │  │  ├─ __init__.py
   │  │  ├─ paths.py
   │  │  └─ config/
   │  │     ├─ __init__.py
   │  │     ├─ paths.example.ini
   │  │     └─ paths.ini            # ignored machine-local values
   │  └─ ghidra/                    # include only for Ghidra experiments
   │     ├─ __init__.py
   │     ├─ project.py
   │     ├─ program.py
   │     └─ config/
   │        ├─ __init__.py
   │        ├─ projects.example.ini
   │        └─ projects.ini         # ignored machine-local values
   └─ artifacts/
```

Use lowercase snake case for the experiment name and stable, role-oriented
script names inside it. `main.py` is optional; do not force a multi-stage
experiment into a single entry point when separate scripts communicate the
execution order more clearly.

## Helper responsibilities

`helpers/project/` is independent of Ghidra and is the only interface scripts
should use for configured filesystem inputs. It should:

- resolve canonical paths under `bin/` and `datasets/`;
- resolve the experiment's `artifacts/` directory;
- expose typed, named accessors instead of raw INI reads in each script;
- validate required file existence and, where recorded, size and SHA-256;
- resolve repository-relative paths against a configured or discovered
  repository root.

Do not hardcode canonical binary or dataset paths in experiment scripts.
Machine-local `paths.ini` is ignored; the adjacent example is committed and
documents the complete schema used by that experiment.

`helpers/ghidra/` is included only when an experiment uses Ghidra. It should:

- start or connect through PyGhidra as appropriate;
- open configured Ghidra projects and internal program paths;
- provide the Ghidra-specific utilities used by that experiment;
- depend on `helpers/project/` when it needs canonical filesystem inputs.

The dependency direction is one-way: `helpers/ghidra/` may depend on
`helpers/project/`; `helpers/project/` must never depend on Ghidra.
Machine-local `projects.ini` is ignored and its example schema is committed.

## Initializing an experiment

Before creating files:

1. Read this document and the technical documentation selected through
   `documentation_structure.md`.
2. Decide whether the request is a new experiment or maintenance of an
   existing one. Keep maintenance in the existing experiment unless migration
   is explicitly requested.
3. Create `experiments/YYYY-MM-DD_HHMMSS_experiment_name/`.
4. Copy only the required helper packages and configuration schemas from the
   most recent compatible experiment. Record that source experiment in the new
   README.
5. Review every copied machine-local setting. Keep populated local INI files
   ignored and commit their adjacent examples.
6. Route every generated report, log, extracted file, intermediate file, and
   snapshot into the experiment's `artifacts/` directory.
7. Write the experiment README with its objective, hypotheses or acceptance
   criteria, canonical inputs, source experiment, scripts, execution order,
   environment requirements, and expected outputs.
8. Run proportionate syntax, configuration, hash, and dry-run checks before
   mutation or external-device operations.

Scripts must derive experiment-relative locations from their own source file,
not from the process working directory. Ordinary Python scripts should use
`Path(__file__).resolve()`. Ghidra-hosted scripts should use the equivalent
source-file facility available in their runtime.

## Maintaining existing experiments

Treat completed experiments as reproducible records. A small maintenance
change stays in the existing directory and must preserve its configuration and
artifact conventions. If a change alters the question, inputs, method, or
acceptance criteria substantially, create a new timestamped experiment and
reference the earlier one.

Never restructure or migrate an existing experiment merely because a newer
layout is available. Migration requires an explicit request and must preserve
traceability to old paths and artifacts.
