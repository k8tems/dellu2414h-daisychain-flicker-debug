# Steps taken

1. Read the project and experiment directory rules, documentation index,
   PM25LD020 segmentation and ROM notes, and the base-address results.
2. The initializer command with `--copy-helper project` failed because uv
   could not persist its interpreter cache. Retried with
   `$env:UV_NO_CACHE='1'` and the same initializer arguments, which created
   this directory. The base-address experiment supplied `helpers/project/`.
3. Used Ghidra `get_program_info` to confirm the open program's hash,
   Turbo186 language, base `0x400000`, and image end `0x43FFFF`. Live MCP
   reads the existing project, so a second checkout was unnecessary.
4. The first patch for the plan tried to replace the file using two patch
   operations. The patch tool rejected it, so used an in-place update.
5. Filled the local PM25LD020 path config and ran
   `.venv\Scripts\python.exe -B <experiment>/scan_far_transfers.py`.
   Size and SHA-256 validation passed. The scan found 100 call and three jump
   encodings. Queried the live Ghidra MCP with `get_xrefs_to` for all 33
   candidate destinations and got 80 call references. Queried
   `disassemble_function` and `decompile_function_by_address` for the 40
   referenced function entries. Several references had no function owner and
   some function bodies omitted instructions, so a listing export was needed.
6. Copied the Ghidra config helper and schema from the base-address
   experiment and checked that both machine-local INIs were ignored.
   Chose an immutable program read using `DefaultProjectData` because the
   project was already open and the MCP had no listing-wide text search or
   address-range instruction export.
7. The user supplied a Ghidra text-search export. Compared its 80 sites
   to the live cross-references and preserved the extracted site/target
   pairs. The first PyGhidra export attempt failed because LaunchSupport
   could not write `java_home.save` under the user settings directory.
   Used the existing JDK explicitly with `--java-home` and directed Ghidra
   runtime settings to the experiment artifact area. Ran
   `export_saved_listing.py --ghidra-install PATH --java-home PATH`
   with Ghidra 12.1.4 and the local JDK 25.0.4. JPype emitted Java property
   customization warnings, but the export completed with a matching
   firmware hash and 80 references.
8. Compared the listing windows and speculative paths against the
   candidate encodings. For the dispatch at `004044A0`, used the switch
   table at `00404805` to verify case entry offsets. Reviewed the three
   apparent jumps as overlapping x86 encodings. Recovered 20 calls by
   matching instruction boundaries, pushes, cleanup, and neighboring code.
9. Used Ghidra `read_memory` to verify format strings, callback entries,
   and startup data writes. Where a site pushed CS rather than a constant
   segment, matched related literal offsets against contiguous strings
   and checked the inferred segment against code and tables in that
   module. Used the called helper at `004051CD` to check that the
   `0087` result participates in a difference-against-threshold test.
10. Added a pass to export computed-call instructions and decoded scalar
    uses of `0xFF00` and reran the immutable export. For direct
    RAM pointer slots, checked initial values using the data copy at reset.
    `00402221` pushes the literal `0xFF00` into an in-flash call. No
    computed reference into the region appeared in the saved project.
11. Ran `.venv\Scripts\python.exe -B <experiment>/build_inventory.py`.
    The script checked agreement among the three reference inventories and
    wrote the reviewed CSV and the indirect slot snapshot. Reviewed the
    interface table against the site totals and the argument evidence.
12. Parsed the Python scripts and JSON artifacts, matched the 30 report
    rows against the 100 calls in the CSV, cross-checked the indirect
    slot totals, and verified local Markdown links. `git diff --check`
    passed for the tracked diff, and `git status` showed only files in
    the new experiment.
13. At the user's request, added callsite and pointer-push addresses to the
    formatter strings in `argument_evidence.json`. Used Ghidra
    `read_memory` to check the NUL-terminated literals and both instruction
    encodings. Followed branches into the shared calls at `004044F2` and
    `0040456B`. The JSON records 50 string pointers across 46 callsites
    and identifies the two sites that forward a caller-supplied pointer.
    Checked that the combined set matches the 48 `0063` calls in
    `callsites.csv`.
