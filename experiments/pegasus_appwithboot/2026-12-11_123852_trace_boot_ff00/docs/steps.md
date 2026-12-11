# Steps

1. On 2026-12-11 JST, the user authorized the proposed experiment. Read the
   experiment rules, Pegasus region map, Turbo186 addressing documentation,
   and prior FF00 findings. The STDP4320 reset documentation prompted
   treating `0x43FFC0` as a presumed external-flash handoff, with earlier
   on-chip execution outside the trace.
2. Confirmed the open image name, hash, and language with Ghidra's
   `get_program_info`. Found PyGhidra in the repository virtual environment
   and the installed custom Ghidra language. Created the experiment with
   `.venv\Scripts\python.exe -B experiments/create_experiment.py pegasus_appwithboot trace_boot_ff00 --copy-helper project`.
   Used the interpreter directly because the earlier experiment encountered
   an access-denied uv cache write. Kept the firmware path in the ignored INI.
3. Chose to decode in a temporary Ghidra program built from the verified
   file. This bypasses saved disassembly and user overrides and lets the
   trace start at the handoff without writing to the open Ghidra project.
4. Ran `.venv\Scripts\python.exe -B <experiment>/trace_boot.py`. PyGhidra
   emitted property-customization warnings during startup, then produced the
   completed 216-state trace. It yielded two structural FF00 terminals and
   one unresolved indirect jump. An independent PowerShell byte scan of
   `0x43DFC0–0x43FFFF` found 39 direct FF00 encodings, matching the
   script's 39 raw candidates in the boot code. Used the traversal to
   distinguish those byte matches from the pre-call paths.
5. Inspected the decoded startup and the raw bytes at `0x43DFF0`,
   `0x43E108`, and `0x43E112`. The graph's shortest path skips a clearing
   instruction even though its loop count is statically nonzero. The primary
   trailer contains exactly the bytes that take the first comparison path.
   Added a focused audit to constrain those branches and record the
   resolved write destinations.
6. Renamed the Ghidra local INI and its example to the repository's ignored
   `ghidra_projects.ini` convention after finding the initial filename was
   untracked and visible to Git.
7. Ran `.venv\Scripts\python.exe -B <experiment>/audit_first_path.py`.
   Evaluated the nonzero clear count and the primary marker comparisons
   against the binary. Audited the copy helper's far-pointer arguments and
   return, then checked that every explicit P-code store before the call
   was accounted for. The nominal path contains 106 instructions including
   the first call. The checker also initializes two candidate pointers to
   zero, so audited the hypothetical first-byte mismatch at both marker
   locations to distinguish the fallback case from the nominal path.
8. Queried the live Ghidra import for the call bytes, the image marker,
   incoming references, and two application decompilations at known
   `0xFF0063` call sites. Saved arguments and responses in
   `artifacts/ghidra_checks.json`. The decompilations showed calls without
   arguments, so kept the diagnostic interpretation based on the boot
   caller's explicit pushes.
9. Reran `trace_boot.py` and `audit_first_path.py` with the same Python
   interpreter from the experiment directory. Verified the 216 states,
   106-instruction nominal path, 132-instruction hypothetical fallback, and
   `0xFF0063` target against the resulting JSON. Checked document links,
   the two ignored local INIs, and the repository diff.
