# Steps

## 2026-12-10, experiment setup

1. The user reported finding firmware writes for other indirect-call slots
   but no assignments for `0x068E` or `0x0914`. They asked to test whether the
   unresolved slots could lead to peripheral-service code in a new experiment.
2. Reviewed the far-call inventory and saved interrupt-handler disassembly.
   The handler starts by clearing `DS`, and the prior inventory leaves both
   startup values unknown. This prompted a plan to trace writers before
   classifying potential targets.
3. Ran
   `uv run --no-project python experiments/create_experiment.py pm25ld020_firmware trace_interrupt_callback_pointers`.
   The command failed while writing uv's interpreter cache. A direct
   `python` invocation then hit an inaccessible Windows Store alias.
   Ran the same initializer with the repository interpreter using
   `.\.venv\Scripts\python.exe experiments/create_experiment.py pm25ld020_firmware trace_interrupt_callback_pointers`.
   This created the experiment scaffold.
4. Ran `Get-FileHash bin/dell_u2414h/firmware/pm25ld020/PM25LD020_C.bin -Algorithm SHA256`.
   The hash matched the documented U7 input. Completed the plan with
   the saved callsites, static checks, and conditional runtime checks.

## 2026-12-10, expanded static analysis

1. Expanded the scope at the user's request to include all other
   indirect far calls. The previous JSON export supplied callsites but
   only selected instruction contexts. Capstone was unavailable in the
   repository interpreter. Copied the `project` and `ghidra` helpers and
   the ignored local configuration from the function coverage audit to
   read the saved listing with PyGhidra. Used `git check-ignore` to
   verify both local INI files.
2. Ran `.venv/Scripts/python.exe -B` with this experiment's
   `trace_pointer_slots.py`, `--ghidra-install "C:/Program Files/ghidra_12.1.4_PUBLIC"`,
   and `--java-home "C:/Program Files/Eclipse Adoptium/jdk-25.0.4.101-hotspot"`,
   redirecting output to `artifacts/run.log`. The initial run failed on an
   incorrect `RefType` import. Corrected the package and reran successfully.
   PyGhidra emitted property customization warnings. The script uses
   explicit getter methods and completed the export.
3. Reviewed stores to the fixed offsets. The nearby far copies and
   paired offset and segment stores prompted a follow-up export of the
   copy routine and caller contexts. Reviewed the saved registration
   cross-reference for `1C42` and the immediate pointer arguments.
4. Added local context for every indexed call, candidate assignments to
   common table bases, and extended context for both stack calls.
   Reran the same command to regenerate `pointer_slots.json`. A byte
   validation initially assumed unprefixed encodings and flagged six
   calls. Confirmed that all six carry the ES override, then checked
   all 267 encodings against the canonical dump. Also checked unique
   callsite addresses, class totals, and the seven copied zero slots.
   Reviewed the results and recorded the unresolved runtime questions.
