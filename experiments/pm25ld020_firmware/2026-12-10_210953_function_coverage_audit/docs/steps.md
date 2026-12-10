# Steps taken

1. Read the project and experiment conventions and the PM25LD020 addressing
   notes. The live Ghidra identity confirmed the canonical image and the
   Turbo186 language. The user requested separate experiments for function
   coverage and flash-tail transfers.
2. Ran `uv run --no-project python experiments/create_experiment.py
   pm25ld020_firmware function_coverage_audit --copy-helper project --copy-helper ghidra
   --source-experiment pm25ld020_firmware/2026-12-09_213524_segments_4000_to_4004_functions`
   with `UV_NO_CACHE=1`. The initial coverage initializer attempt supplied
   only the source basename and failed to resolve it. The group-relative
   source path allowed both initializations to succeed.
3. Copied the local INI settings from the source experiment and used
   `git check-ignore` to verify both destination INI files were ignored.
   Confirmed the repository's virtual environment had PyGhidra 3.2.0.
4. Ran `.venv/Scripts/python.exe -B` with this experiment's script and
   `--ghidra-install "C:/Program Files/ghidra_12.1.4_PUBLIC"` and
   `--java-home "C:/Program Files/Eclipse Adoptium/jdk-25.0.4.101-hotspot"`.
5. Reran with output redirected to `artifacts/run.log` after simplifying
   the far-call operand extraction and fill count. The Java bridge emitted
   warnings while installing Python property shortcuts. The script used
   explicit Java methods and exited successfully with the same report counts.
6. Parsed the Python sources and checked the JSON for consistent inclusive
   gap sizes, the three one-byte ranges, and unique candidate addresses.
   Grouped the evidence by gap location and candidate priority.
