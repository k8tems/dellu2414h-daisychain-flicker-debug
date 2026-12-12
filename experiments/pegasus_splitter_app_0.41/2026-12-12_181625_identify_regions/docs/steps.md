# Steps

1. On 2026-12-12 JST, read the repository experiment and documentation
   guides, the AppwithBootCode 0.60.21.40 region experiment, and the
   Turbo186 addressing and internal-ROM notes. Ghidra reported the open
   program at `/Pegasus Splitter App 0.41`, using
   `x86:LE:16:Turbo186`. Its executable SHA-256 matched the local
   `PM25LD020_C.bin` by `Get-FileHash`. Ghidra showed three initialized
   blocks. Used the prior experiment's method and treated its offsets
   as comparison evidence.
2. The initializer's command-line group validator accepts snake_case
   and rejects periods. To preserve the user-specified group spelling,
   used `.venv/Scripts/python.exe -B -c` to import
   `experiments/create_experiment.py` and call
   `create_experiment("pegasus_splitter_app_0.41", "identify_regions",
   copy_helpers=["project"],
   source_experiment=Path("pegasus_appwithboot/2026-12-11_120725_identify_regions"))`.
   This used the standard scaffold and helper-copy code for the new
   experiment.
3. Read the Ghidra startup listing and the first 64 bytes at
   `0xFF0000`. The listing showed that the initialized-data copy
   starts at `0x42F200`, and the high capture began with regularly
   spaced jump opcodes. Recorded the plan. Copied `survey_image.py`
   from the reference experiment and adapted it to survey all three
   inputs. Set each expected size and SHA-256 in the copied project
   helper and copied the revised config example to the ignored
   `paths.ini`.
4. Ran `.venv/Scripts/python.exe -B <experiment>/survey_image.py --check`
   and then reran the command without `--check`. All three input hashes
   matched. The long flash FF gap covered the reference boot address,
   so checked the flash tail independently for a surviving handoff.
   The EDID survey found two records in flash and two in low memory.
   The address of the low-memory `DELL 1704FPT` EDID suggested a direct
   comparison with the bytes at the startup-copy source.
5. Collected all six Ghidra function pages and selected memory windows,
   disassembly, and references. The flash tail has one far jump to the
   application. The ROM call reference to `0xFF0063`, the `E9` entries
   at `0xFF0000`, and the far jump at `0xFFFFE0` prompted separate
   checks of the jump table and high-memory startup. The first
   low-memory words point into both code-bearing blocks, so checked
   handler bytes and startup writes before describing the first
   vector slots. Saved exact query arguments and returned data in
   `artifacts/ghidra_snapshot.json`.
6. Ran `.venv/Scripts/python.exe -B <experiment>/cross_check_regions.py`.
   It verified the three initialized ranges, 19 live byte windows,
   1,387 unique function entries, and the application startup bytes.
   The low-memory comparison found an identical 128-byte EDID at
   the expected destination and differences elsewhere in the copy span.
   The script recorded the first vector-like slots and 62 high-memory
   jump entries in `artifacts/cross_checks.json`.
7. Reran `survey_image.py` and `cross_check_regions.py` from the
   experiment directory with Python `-B`. Both outputs reproduced
   byte for byte by `Get-FileHash`. Checked the documented fill runs,
   tail jump addresses and targets, `PEGG` positions, EDID names and
   offsets, jump-table count and target, and startup-copy endpoint
   against the generated JSON with a short Python assertion block.
   Checked the experiment file list with
   `git status --short --untracked-files=all` and verified that
   `git check-ignore` reports the local INI.

## Approved Memory Map follow-up

1. The user approved the 15-block layout. Read the Ghidra scripting
   conventions and checked the live program identity and current three
   blocks with the Ghidra connector. The connector can read blocks and
   edit some symbols, but exposes no block changes or script execution.
   The `dellu2414h` project is open with local project lock files.
   Confirmed that the target's existing checkout is exclusive, as
   required by `MemoryMapDB.split` in the installed Ghidra build
   (checked with `javap -c -p` on `SoftwareModeling.jar`).
2. Wrote `apply_memory_map.py` for the open program's PyGhidra console.
   The script checks program identity and existing block ranges, applies
   the approved splits and permissions in one transaction, and hashes
   all three initialized spans before and after. It also applies the
   approved labels and records the startup copy destination.
3. Ran an inline Python test with `.venv/Scripts/python.exe -B -` using
   the Ghidra 12.1.4 headless PyGhidra launcher. Built an in-memory
   `ProgramDB` named `Pegasus Splitter App 0.41` from the three
   configured files and the original Ghidra block permissions. Loaded
   `apply_memory_map.py` with `importlib` and called
   `apply_memory_map(program)` twice. Both calls verified all 15
   initialized blocks and identical mapped bytes. An assertion checked
   that the four labels appeared exactly once after the second run.
   PyGhidra emitted property-customization warnings and exited zero.
4. The live program still needs the script run in its own console. From
   the active target program, run this single command and save after the
   script reports 15 verified blocks.

   ~~~python
   import runpy; _ = runpy.run_path(r"E:\Projects\dellu2414h-daisychain-flicker-debug\experiments\pegasus_splitter_app_0.41\2026-12-12_181625_identify_regions\apply_memory_map.py", init_globals={"currentProgram": currentProgram})
   ~~~
