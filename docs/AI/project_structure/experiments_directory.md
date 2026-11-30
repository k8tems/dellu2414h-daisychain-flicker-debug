# Experiments directory

Read this document before planning, creating, or modifying an experiment.

## Experiment groups

Experiments are organized beneath user-defined groups. A group is an
organizational boundary exclusive to `experiments/`; do not mirror the group
hierarchy under `docs/`, `datasets/`, `bin/`, or elsewhere in the repository.

Use the group specified by the user. Do not invent a new group. If the group is
not specified and the correct existing group is ambiguous, ask the user which
group to use before creating the experiment. Create a new group only when the
user explicitly names or approves it.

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

Create new experiments within the selected group using local time and a
sortable timestamp:

```text
experiments/
└─ group_name/
   └─ YYYY-MM-DD_HHMMSS_experiment_name/
      ├─ docs/
      │  ├─ plan.md                    # pre-experiment intent and method
      │  └─ result_interpretation.md   # created after execution and reviewed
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

Use lowercase snake case for group and experiment names and stable,
role-oriented script names inside an experiment. `main.py` is optional; do not
force a multi-stage experiment into a single entry point when separate scripts
communicate the execution order more clearly.

### Experiment initializer

Use `experiments/create_experiment.py` to create the timestamped directory,
experiment plan, and tracked `artifacts/` directory. Pass the user-approved
group and experiment name as lowercase snake_case positional arguments:

```powershell
uv run --no-project python experiments/create_experiment.py group_name experiment_name
```

Copy only required helper packages. Repeat `--copy-helper` for each selected
package; by default they are copied from the latest experiment in the group:

```powershell
uv run --no-project python experiments/create_experiment.py `
  group_name experiment_name `
  --copy-helper project `
  --copy-helper ghidra
```

Use `--source-experiment` when the latest experiment is not the most recent
compatible source. The initializer excludes Python caches and machine-local
INI files that have adjacent `.example.ini` schemas.

The script implements the creation format described in this document. Any
change to the experiment creation format—including naming, directory layout,
required plan or results sections, helper-copy rules, configuration treatment,
or artifact conventions—must update `experiments/create_experiment.py` in the
same change. Likewise, changes to the script's creation behavior must update
this document.

Do not create an experiment-level README. Store pre-experiment identity and
intent in `docs/plan.md`, including the objective, hypotheses or acceptance
criteria, canonical inputs, source experiment, selected helpers, scripts and
execution order, environment requirements, and expected outputs. Store actual
execution status, observations, evidence, deviations, conclusions, and open
questions in `docs/result_interpretation.md`.

The initializer creates `docs/plan.md` but not the interpretation document.
After running the experiment, generate machine-readable evidence and other raw
outputs under `artifacts/`, then draft `docs/result_interpretation.md` from that
evidence. Treat it as a reviewable interpretation rather than script-generated
output. Revise it through post-experiment discussion when the user requests
updates, and preserve the accepted version when the experiment is complete.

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
   `../documentation_structure.md`.
2. Decide whether the request is a new experiment or maintenance of an
   existing one. Keep maintenance in the existing experiment unless migration
   is explicitly requested.
3. Identify the user-specified group. If the correct group is ambiguous, ask
   the user before creating anything. Do not invent a group.
4. Run `experiments/create_experiment.py` to create
   `experiments/<group>/YYYY-MM-DD_HHMMSS_experiment_name/`.
5. Copy only the required helper packages and configuration schemas from the
   most recent compatible experiment. Record that source experiment in the new
   `docs/plan.md`.
6. Review every copied machine-local setting. Keep populated local INI files
   ignored and commit their adjacent examples.
7. Route every generated report, log, extracted file, intermediate file, and
   snapshot into the experiment's `artifacts/` directory.
8. Complete `docs/plan.md` with the objective, hypotheses or acceptance
   criteria, canonical inputs, source experiment, scripts, execution order,
   environment requirements, and expected outputs. After execution, draft and
   review `docs/result_interpretation.md` from the evidence in `artifacts/`.
9. Run proportionate syntax, configuration, hash, and dry-run checks before
   mutation or external-device operations.

Scripts must derive experiment-relative locations from their own source file,
not from the process working directory. Ordinary Python scripts should use
`Path(__file__).resolve()`. Ghidra-hosted scripts should use the equivalent
source-file facility available in their runtime.

## Maintaining existing experiments

Treat completed experiments as reproducible records. A small maintenance
change stays in the existing directory and must preserve its configuration and
artifact conventions. If a change alters the question, inputs, method, or
acceptance criteria substantially, create a new timestamped experiment in the
appropriate user-specified group and reference the earlier one.

Never restructure or migrate an existing experiment merely because a newer
layout is available. Migration requires an explicit request and must preserve
traceability to old paths and artifacts.
