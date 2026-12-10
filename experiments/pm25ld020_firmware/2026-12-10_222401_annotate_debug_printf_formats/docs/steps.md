# Steps

## 2026-12-10

1. Confirmed the active Ghidra program's path, SHA-256, image base, and
   Turbo186 language. Reviewed the earlier formatter inventory, which
   identifies `FF00:0063` and its far-pointer argument.
2. Ran `uv run --no-project python experiments/create_experiment.py pm25ld020_firmware annotate_debug_printf_formats --copy-helper project --copy-helper ghidra --source-experiment pm25ld020_firmware/2026-12-10_214443_trace_interrupt_callback_pointers`
   with the uv cache disabled. Copied the machine-local settings from the
   pointer experiment and later confirmed Git ignores both copies.
3. Ran the repository interpreter with `-B` and `audit_formats.py`, using
   `--ghidra-install "C:/Program Files/ghidra_12.1.4_PUBLIC"` and
   `--java-home "C:/Program Files/Eclipse Adoptium/jdk-25.0.4.101-hotspot"`.
   Redirected output to `artifacts/run_before.log`. PyGhidra emitted its
   property customization warnings and still produced the baseline. All
   48 matching byte sequences were instructions in the saved listing.
4. Read the baseline comments, including the EOL comment at `0x401D6A`.
   Found seven gaps, all outside the saved function bodies. Reviewed the
   format pointer pushes and branch origins. Verified the dispatcher
   segment against the encoded far entry call and compared the version
   stub's `CS:2D99` with the adjacent timestamp and library segment.
5. Ran `review_formats.py propose` to decode and record the strings.
   Applied all seven EOL comments in the live Ghidra program using
   `set_disassembly_comment` and recorded the tool responses. Preserved
   multiple distinct formats at the two shared callsites.
6. Reran the audit with `--output after.json`, redirecting the output to
   `artifacts/run_after.log`. The tool accepted the seven live edits,
   while the read-only disk snapshot still contained the original
   comments. The comparison initially flagged the mismatch. Updated the
   verifier to distinguish live tool receipts from on-disk verification,
   then ran `review_formats.py verify` to record both states.
