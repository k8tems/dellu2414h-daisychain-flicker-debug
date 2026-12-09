# Steps taken

1. Read the project and experiment conventions, documentation index,
   Turbo186 segmentation note, and ROM note. Confirmed the live Ghidra
   program's language, canonical hash, and base with `get_program_info`.
2. Set `UV_NO_CACHE=1` and ran
   `uv run --no-project python experiments/create_experiment.py pm25ld020_firmware segments_4000_to_4004_functions --copy-helper project --copy-helper ghidra`.
   Copied the local INI settings from the earlier experiment.
3. The first byte-survey command used the wrong working directory for the
   relative Python path. Reran from this experiment with the copied project
   helper, which validated the hash. The immediate far-transfer scan found
   target encodings using `4000` and `4003`, including targets above
   `0x4004FF`. This motivated a segment-aware inventory in addition to
   reviewing the first five base windows.
4. The first export command could not open its redirected log because the
   runtime settings directory had not been created. Created the directory
   under `artifacts/`, then ran `export_evidence.py --ghidra-install PATH
   --java-home PATH` using Ghidra 12.1.4 and JDK 25.0.4. The immutable
   program export checked the hash and language and recorded 53 Ghidra
   entries in the wider survey window.
5. Compared direct encodings, sequential pseudo-disassembly, Ghidra
   function ranges, and caller references. Pulled live decompilation for
   the far-call destinations and byte windows for the boot jump, near
   entry shims, false division references, and the service loop. The
   callable service-loop entry was absent as a function from the live
   decompiler, so its interface came from the call and raw instructions.
6. Checked all immediate `PUSH imm16` encodings in the dump for values
   `4000–4004`. The `4003` push at `0x400345` supplies the code-copy
   source pointer; the two `4000` pushes are followed by calls without
   an accompanying explicit offset. No corresponding push encoding was
   found for `4001`, `4002`, or `4004`. The sweep does not resolve
   computed code pointers.
7. Compared the observed operations with the standard library references
   and GCC integer runtime descriptions. Filled `function_catalog.json`
   by hand from the instruction and caller evidence, keeping mapping
   confidence separate from confidence in entry ownership.
8. The first validation read used the Windows default text encoding and
   failed on UTF-8 evidence. Reran with explicit UTF-8. Confirmed 26
   unique catalog entries, coverage of all 17 direct destinations and
   all saved early Ghidra entries, 16 standard-function analogs, matching
   live byte windows, correct displacement targets for the two false
   references, and valid Python syntax. The two local INIs were ignored
   by Git.
9. At the user's request, read `0x43FFB0–0x43FFFF` with Ghidra MCP and
   separated the stub start `0x43FFC0` from its jump at `0x43FFCF`.
   Checked function membership and cross-references. The live reference
   says call, but the saved byte sequence starts with the far-jump
   opcode `EA` at that site. Recorded the full instruction sequence
   and the limits on reset-time interpretation in the artifact and report.
10. Tried Ghidra MCP `rename_data` at `0x43FFC0` and `0x43FFCF`.
    Both returned `NOT_FOUND` because neither address has defined data
    or a symbol. The MCP exposes renaming but has no label-creation
    operation, so added end-of-line comments with the proposed names
    at the exact addresses.
