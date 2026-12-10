# Steps taken

1. Read the project and experiment conventions and the PM25LD020 addressing
   notes. The live Ghidra identity confirmed the canonical image and the
   Turbo186 language. The user requested separate experiments for function
   coverage and flash-tail transfers.
2. Ran `uv run --no-project python experiments/create_experiment.py
   pm25ld020_firmware flash_tail_transfer_audit --copy-helper project --copy-helper ghidra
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
5. The first run exited successfully with zero hits, but its saved listing
   showed the jump at `0x420080`. Changed the near scan to identify relative
   jumps from their encodings and compare listed, stored, and flat targets.
   The rerun found three such jumps with a `CALL_RETURN` flow override.
6. Used a Python byte sweep over all five-byte windows beginning with
   `9A` or `EA` to check the zero listed-far count. Found one match at
   `0x419827` and expanded the report to preserve raw opcode matches that
   overlap listing units. Reran the audit with the same settings and
   redirected output to `artifacts/run.log`.
7. Reviewed all four rows against the operand bytes, target fill runs, and
   listing boundaries. The Java bridge emitted warnings while installing
   Python property shortcuts. The script used explicit Java methods, exited
   successfully, and produced the expected report.
