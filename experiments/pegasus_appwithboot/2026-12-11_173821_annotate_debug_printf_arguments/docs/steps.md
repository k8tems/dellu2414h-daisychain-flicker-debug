# Steps

1. On 2026-12-11 JST, confirmed the active Pegasus image and the requested
   pre-comment and end-of-line format at `0x4069DD`. Read the experiment
   rules and the earlier Pegasus and PM25LD020 experiment records.
2. Ran `.venv\Scripts\python.exe -B experiments/create_experiment.py pegasus_appwithboot annotate_debug_printf_arguments --copy-helper project`.
   Copied the local path configuration and the compatible in-memory
   Ghidra loader. Capstone was absent from this environment. Used the
   already configured Turbo186 Ghidra decoder.
3. Queried live references to `0xFF0063` with a limit of 200 and captured all
   114 returned rows. The earlier continuation experiment recorded 85,
   so this experiment uses a fresh snapshot.
4. Captured 1,544 function entries in seven pages and checked incoming
   refs at each direct call. Fourteen sites had explicit incoming
   references. The forward walk could use these edges when a shared
   printing block lacked a complete Ghidra function body.
5. Ran `.venv\Scripts\python.exe -B <experiment>/inventory_arguments.py`.
   The first run failed on a null pseudo-disassembly result. Guarded that
   case and reran. This found 115 raw/direct candidates. Some switch
   branches had no decoded predecessor, so added a fallback seeded by the
   raw `PUSH CS` and immediate push at the end of a setup block. Verified
   the two incoming paths at `0x4069DD`. Restricted fallback seeds to
   blocks with missing push predecessors after a test produced an
   overlapping decode at `0x407DA7`.
6. The pointer words at `0x40C294` and `0x4297C8` came from the
   enclosing functions' stack parameters. Fetched 17 references to
   `0x40C281` and 142 to `0x4297B5`, and traced their arguments in
   the same inventory. Retained these as wrapper evidence because the
   direct instructions have caller-dependent formats.
7. Extended backwards tracing across explicitly cleaned-up calls and
   preserved call-result and memory expressions where possible. Ran the
   inventory and `review_arguments.py` to produce the comment proposal.
   Reviewed detached diagnostic groups using their repeated strings and
   common selector. Kept single printable matches without corroboration
   out of the batch. Live Ghidra returned no reference from `0x421FF4`,
   so recorded its raw bytes and candidate text without annotating it.
8. Read the live EOL comment at `0x4069DD` and found it empty. Used the
   connector to set the PRE and EOL blocks. The setter reported the
   stored PRE, and a new disassembly read returned the expected EOL.
9. Ran `.venv\Scripts\python.exe -B <experiment>/verify_comments.py`.
   The native Ghidra transaction verified 111 comment pairs in memory.
   A second pass produced no changes. The test preserved seeded notes
   and removed the old standalone marker. Kept the bulk live apply
   pending because the connector can replace comments individually
   but cannot read existing PRE comments or run the guarded script.
10. On the user's request, added the paste-ready PyGhidra console entry
    point `apply_comments_inline.py` and removed the program-level hash,
    language, and image-base checks from the applicator. The per-call
    byte comparison remains in place. Executed each console line
    separately with a mocked console both with and without a supplied
    monitor. Reran `verify_comments.py` in Ghidra's in-memory program
    and verified the same 111 comment pairs. The live batch remains
    pending.
