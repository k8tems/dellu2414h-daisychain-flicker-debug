# Steps

1. On 2026-12-11 JST, the user requested a companion experiment on the
   Pegasus Splitter App. Used the executable application region and
   `0x43DFC0` handoff from the region map for the trace. The version-and-table
   region also carries the Splitter App name, so planned a separate spot
   check for early-startup references into that region.
2. Ran `.venv\Scripts\python.exe -B experiments/create_experiment.py pegasus_appwithboot trace_splitter_app_ff00 --copy-helper project --copy-helper ghidra`.
   It copied the helpers from the previous boot trace. Copied its two
   ignored local INIs and adapted its trace script for the application.
3. The connector again reported the same image hash and base. Used a fresh
   in-memory program to avoid depending on saved control-flow overrides.
4. From the repository root, ran `.venv\Scripts\python.exe -B <experiment>/trace_app.py 2> <experiment>/artifacts/trace_stderr.log`.
   PyGhidra reported the same property-customization warnings as the boot
   run and completed. The 56-state graph had one terminal, the call at
   `0x400424`. An independent PowerShell byte search of the first 4 KiB
   found earlier FF00 opcode patterns, so used the reachable execution
   order to distinguish them from the first call.
5. Inspected the decoded startup and found that the graph's shortest
   path skips a clear despite the nonzero count at `JCXZ`. Ran
   `.venv\Scripts\python.exe -B <experiment>/audit_application_path.py` to
   verify the relevant bytes, take the clear fallthrough, and account for
   the stores. The resulting path contains 56 instructions including the
   call. Used the same audit to locate the version string at `0x43A530`.
6. Checked raw memory around the call and version string in live Ghidra
   and queried call and data references. Captured all six queries in
   `artifacts/ghidra_checks.json`. There were no exact references to the
   version string or its region base in the live listing, so kept the
   data-region finding limited to startup and those two specific addresses.
7. Reran the audit from the experiment directory and verified the generated
   JSON hash was identical. Cross-checked the instruction counts and callsite
   against the artifacts, both ignored local INIs, and the report links.
