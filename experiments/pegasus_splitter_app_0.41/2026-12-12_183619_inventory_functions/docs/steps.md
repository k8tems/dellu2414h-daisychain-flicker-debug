# Steps

1. On 2026-12-12 JST, read the repository experiment and documentation
   guides, the requested AppwithBootCode function inventory, and the
   preceding 0.41 region map. Read the reference inventory's decoder,
   entry classification and Ghidra helper. The open program reported
   the expected flash SHA-256, 15 mapped blocks, and 1,558 functions.
   The executable IROM blocks and existing IROM entries supported
   including IROM in the sweep. Used the low-memory capture only for
   the destinations encoded in the initial vector slots.
2. Ran `.venv/Scripts/python.exe -B -c` with
   `create_experiment("pegasus_splitter_app_0.41", "inventory_functions",
   copy_helpers=["project", "ghidra"],
   source_experiment=Path("pegasus_appwithboot/2026-12-11_130232_inventory_functions"))`
   through the initializer's Python API, keeping the dot in the
   requested group name. Used `Copy-Item` to copy the reference
   `inventory_functions.py` and to replace the project helper, package
   export, and input example with their versions from the preceding
   0.41 region experiment. Configured ignored local INIs from the
   examples. The Ghidra/Java settings used Ghidra 12.1.4 and
   Adoptium JDK 25.0.4.101.
3. Queried `get_program_info`, `list_segments`, and `list_functions`
   with page size 250 at offsets 0, 250, 500, 750, 1000, 1250 and
   1500. The final page returned 58 entries. Saved the complete baseline
   and page sizes in `artifacts/ghidra_functions.json`. Confirmed the
   IROM version and timestamp terminators with a Python
   `Path.read_bytes()` check at file offset `0x4A9` and excluded that
   span from the pattern search.
4. Adapted the script for disjoint 0.41 flash and IROM ranges. Kept
   the reference frame patterns and body walk, and added roles from the
   startup rows, the 62 IROM dispatch slots and their decoded targets,
   and the initial low-memory vectors. Ran
   `.venv/Scripts/python.exe -B <experiment>/inventory_functions.py 2>
   <experiment>/artifacts/inventory_stderr.log`. The first run completed
   with six unlisted call-backed IROM targets and four flash matches
   in the pattern-and-return tier. The launcher emitted PyGhidra
   property-customization warnings.
5. Inspected the counts, callers, frame and epilogue matches with a
   Python stdin snippet against `inventory.json`. Queried the live
   listing for each high-priority entry, its references, and raw
   prologue, epilogue and caller bytes. Checked the four flash entries
   with `get_function_by_address`. Three were covered by existing
   Ghidra functions whose supposed entries contain printable strings.
   Confirmed those strings with `read_memory`.
6. Ran a targeted Python stdin scan of the application code range for
   `9A` far calls and `E8` relative calls landing at the four flash
   candidate starts or their existing owner entries. Calculated far
   targets as `(segment << 8) + offset` and used a linear nonwrapping
   displacement for the initial `E8` search. It found one raw hit at
   `0x411F39` for `0x40FC0E`. Live Ghidra reported a different
   destination, `0x41FC0E`, so used the raw `CALLF` to the enclosing
   dispatcher to recover CS. The CS-relative switch table linked case
   `0x0001` to a path that reaches the call. Recalculating the target
   in that CS agreed with the prologue at `0x40FC0E`. Saved the live
   calls and responses, including the recorded conflicting reference,
   in `artifacts/ghidra_spot_checks.json`.
7. Added the targeted dispatcher check to `inventory_functions.py`.
   Ran the command from step 4 with stderr directed to
   `inventory_dispatch_stderr.log`. The check failed because its
   instruction-byte guard used `0x411E95` for the table-count load.
   Located that sequence at `0x411E97` using `bytes.index` in the raw
   capture, corrected the guard, and reran with stderr directed to
   `inventory_final_stderr.log`. The case walk reached the call
   boundary and the calculated destination was `0x40FC0E`.
8. Reran `inventory_functions.py` from the experiment directory with
   Python `-B` and stderr redirected to
   `artifacts/inventory_repro_stderr.log`. Both reports reproduced byte
   for byte according to `Get-FileHash`. A Python stdin check confirmed
   JSON/CSV address and name agreement, all 1,558 original entries, the
   seven unlisted candidates, and matching raw bytes in all 41 live
   memory windows. Confirmed both local INIs are ignored with
   `git check-ignore` and checked the file list with
   `git status --short --untracked-files=all`.

## Apply the call-backed entries

1. After the user asked to apply the findings, checked the live program
   identity and 1,558-entry baseline again. The Ghidra connector exposes
   symbol edits but cannot create functions, disassemble undefined bytes
   or install call overrides. The live project remains open with its
   project lock files. Used the reference experiment's bounded
   disassembly and function-body checks to prepare a PyGhidra script.
2. Read the seven candidate extents, exact prologues and far returns from
   the inventory and spot checks. Rechecked the three earlier entries
   beginning in embedded strings. Ghidra still reports those existing
   enclosing bodies. Scoped the application script to the seven
   individually call-backed entries and the verified flash call
   correction. The three possible boundary repairs remain in the review
   record.
3. Wrote `apply_call_backed_functions.py` to check the program identity
   and candidate bytes, disassemble within the expected bounds, reject
   overlaps, require the matching return in each body and apply the
   `0x411F39` → `0x40FC0E` override in one transaction. Verified the
   installed Ghidra APIs with `javap` against `SoftwareModeling.jar`.
4. Piped an inline verification program to
   `.venv/Scripts/python.exe -B - <experiment>` with stderr under
   `artifacts/apply_functions_test_stderr.log`. The first test stopped
   at the identity check because `ProgramDB.setName` did not rename the
   temporary domain file. The retry used the temporary file's actual
   path as the expected path in the imported test module, while the
   console script retains the real project path. The test used the
   experiment's in-memory importer and inserted the observed erroneous
   default call reference. The script created seven functions,
   confirmed their far returns, and retained seven functions on a
   second run. The final test also checked Ghidra's override-aware
   p-code, which returned a direct call to `0x40FC0E`. Diagnostic output
   is in `apply_functions_retry_stderr.log` and
   `apply_functions_verified_stderr.log`.
5. Applying to the live program requires running the script in its
   PyGhidra console. Save after the console reports the created entries
   and verified call override.

   ~~~python
   import runpy; _ = runpy.run_path(r"E:\Projects\dellu2414h-daisychain-flicker-debug\experiments\pegasus_splitter_app_0.41\2026-12-12_183619_inventory_functions\apply_call_backed_functions.py", init_globals={"currentProgram": currentProgram})
   ~~~
6. At the user's request, saved the console command as
   [a paste-ready snippet](../run_apply_call_backed_functions.py) and
   marked the implementation with the PyGhidra Script Manager runtime
   directive. Verified that the snippet passes the active program to the
   implementation path when submitted as a single line.

## Bounded body walk after the live console failure

1. The user reported that the original script stopped at `0x40FC0E`
   because the decoded body failed the bounds or return check. Queried
   the live program and found the original 1,558 function entries. The
   return at `0x41031A` had no containing function and the previous
   transaction had rolled back.
2. Replaced the recursive function-body command with a bounded walk
   through the installed listing. It decodes missing instructions as
   they are reached, keeps branch and fallthrough traversal inside
   the verified body range, and requires the known teardown and far
   return to be reachable. The updated error reports the stopped paths.
3. Ran a Python stdin test with `.venv/Scripts/python.exe -B -` using
   the existing headless importer, the real captures, a partly
   disassembled application entry, existing code outside the candidate,
   and the bad flash call reference. The revised script created seven
   functions and verified override-aware p-code. The rerun found the
   same seven without creating duplicates.
4. Tried synthetic branch and fallthrough variations in separate
   headless fixtures to reproduce a walk outside the range. Those
   attempts did not reproduce the out-of-bounds body. A final test
   instead ran the original disassembly and function-body commands on
   the partially disassembled real input from step 3. That reproduced
   the missing return. The revised walk then reached `0x41031A`,
   created all seven functions, verified that their bodies stayed
   within bounds, and confirmed the call override. Test diagnostics are
   under `artifacts/apply_functions_*stderr.log`.
