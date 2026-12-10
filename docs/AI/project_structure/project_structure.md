# Project structure

This repository is an evidence-driven investigation of Dell U2414H flickering
with DisplayPort 1.2 and MST daisy-chaining enabled. Its structure separates
canonical inputs, captured datasets, reproducible experiments, and accumulated
technical documentation.

```text
README.md                  # human-authored; AI edits require an explicit request
AGENTS.md
docs/
└─ AI/                     # AI-maintained documentation
bin/                       # local binary inputs; payloads are ignored by Git
datasets/                  # canonical captures and collected observations
experiments/               # grouped, self-contained investigations
logs/                      # timestamped general-purpose working notes and TODOs
pyproject.toml
uv.lock
```

Do not create a repository-level `src/<project_name>/` package merely to hold
experiment code. The repository is an experimental workspace, not currently
an installable Python package. Reconsider shared packaging only when a stable,
genuinely shared application or library exists.

For the experiment directory layout and its rules, read
[`experiments_directory.md`](experiments_directory.md) before planning,
creating, or modifying an experiment.

## General-purpose working notes

Use the repository-level `logs/` directory for quick, informal notes, TODOs,
and observations that are useful during ongoing work but are not yet canonical
technical documentation, captured datasets, or reproducible experiments.

Name new notes with the local creation date and time followed by a short,
lowercase underscore-separated description:

```text
logs/YYYY_MM_DD_HH_mm_description.md
```

For example:

```text
logs/2026_12_02_22_30_test_other_ground_vias.md
```

Keep each note understandable from its text and record whether statements are
observations, intended follow-up work, or hypotheses. Move durable conclusions
into the relevant document under `docs/AI/`; place captured evidence in
`datasets/`; and use `experiments/` when reproducible procedure, configuration,
provenance, and artifacts are required. Do not treat an informal `logs/` note
as canonical evidence merely because it is committed to the repository.

## Canonical binary inputs

Use `bin/` for locally held firmware images, executables, installers, and other
binary research inputs:

```text
bin/
├─ binwalk/
│  └─ binwalk.exe
├─ dell_u2414h/
│  └─ firmware/
│     ├─ a25l040a/
│     │  └─ A25L040A0-F.bin
│     └─ pm25ld020/
│        └─ PM25LD020_C.bin
└─ xtw100/
   ├─ firmware/
   │  └─ stm32f103c8t6/
   │     └─ xtw100编程器固件.bin
   └─ desktop_client/
      ├─ readme.txt
      ├─ supported_chips.txt
      ├─ XTW100.exe
      ├─ XTW100.ini
      └─ XTW100.txt
```

The user identified `bin/binwalk/binwalk.exe` as the local Windows Binwalk
executable. It is 4,009,472 bytes with SHA-256
`418392553d26406490decd8a9284a78ee8b60bab59b73ab7fa1a7fda7edf352a`.
Its version and upstream release source have not been recorded.

The [U7 hardware inventory entry](../dell_u2414h/hardware.md#u7) records the
PM25LD020 image's size, SHA-256, and provenance.

Binary payloads under `bin/` must remain ignored by Git for intellectual-
property reasons. The directory layout itself may be documented under
`docs/AI/`, but AI agents must not create documentation or README files under
`bin/`. Any README the user adds there is a personal note and is human-owned.

Treat acquired files under `bin/` as canonical inputs and do not overwrite
them. Record their source, size, SHA-256, and relevant transformations in the
corresponding technical document or experiment README.

When a task involves reviewing or annotating debug formatter calls in the
PM25LD020 firmware, consult the
[debug string comment convention](../firmware/pm25ld020/debug_string_comment_convention.md).

When a function or data item in the XTW100 firmware is assigned a label in
Ghidra, add its address, exact label, and brief context to
[`../xtw100/firmware/labels.md`](../xtw100/firmware/labels.md). Keep this table
synchronized with the analysis database so later experiments can distinguish
analyst-assigned names from symbols present in the firmware.

When the user asks to rename a function or data label, do not propagate that
rename into past experiments. Completed experiment contents preserve the names
and analysis state used when they were executed, and generated files under
their `artifacts/` directories are immutable historical evidence. Apply the
new name only to the current analysis database and current technical label
documentation unless the user explicitly requests a new experiment.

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
