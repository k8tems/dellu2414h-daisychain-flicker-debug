# Steps

1. On 2026-12-11 JST, the user requested a new Pegasus flow-override
   experiment and expressly withheld execution of the bulk apply script.
   Reviewed the Pegasus region map, Turbo186 addressing notes, previous
   PM25LD020 flow overrides, and Ghidra's flow-override API. The earlier
   PM25LD020 overrides had unresolved near-jump addressing, so chose to
   check the raw instructions and targets before suggesting overrides.
2. Ran `.venv\Scripts\python.exe -B experiments/create_experiment.py pegasus_appwithboot inventory_flow_overrides --copy-helper project --copy-helper ghidra`.
   Copied the prior function inventory's ignored configurations. The live
   connector reported the expected program hash and 1,543 functions.
3. Retrieved `list_functions` at offsets 0, 250, 500, 750, 1000, 1250,
   and 1500 with a limit of 250. The seven pages contained 1,543 unique
   entry addresses. Saved this snapshot and used a fresh in-memory
   program to recover raw control flow independently of live overrides.
4. Ran `.venv\Scripts\python.exe -B <experiment>/inventory_flow_overrides.py 2> <experiment>/artifacts/inventory_stderr.log`.
   The read-only traversal checked 1,548 entry seeds and located 13 direct
   unconditional jumps to other known entry points. No site met the
   initial tail-call rule. The usual PyGhidra startup diagnostics appeared,
   and the analysis completed with no per-body instruction cap hits.
5. Queried `get_xrefs_from` at all 13 sites. Each had a stored
   `UNCONDITIONAL_CALL` reference to the encoded target. This prompted
   checking for existing call-style overrides to clear. Checked live
   disassembly for the three shared-block candidates and raw bytes at
   their common return paths. Saved the raw query results and the six
   proposed clear actions in separate artifacts. The remaining transfers
   are boot dispatch or fallback sites with unresolved call semantics.
6. Generated the review and batch scripts from the address decisions.
   In Python, exercised the review iterator against a mocked listing and
   verified all 13 addresses, their order, and end-of-list behavior.
   Parsed the batch script with `ast.parse` and compared its six literal
   rows against the saved decisions and raw jump records. Did not import
   or run the bulk script.
