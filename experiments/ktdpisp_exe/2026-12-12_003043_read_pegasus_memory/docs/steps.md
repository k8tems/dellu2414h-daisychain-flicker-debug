# Steps

1. Read the experiment layout rules, documentation index, Pegasus
   chip-debug note, and prior KtdpIsp.exe packet trace. Continued in the
   existing user-selected `ktdpisp_exe` group because the task extends
   the host tool's Pegasus read path.
2. Confirmed the live Ghidra program was the same KtdpIsp.exe binary.
   Used `decompile_function_by_address` and `disassemble_function`
   to check NVIDIA wrappers at `0x0043CDC0`, `0x0043D130`,
   `0x0043D9B0`, `0x0043CD60`, and `0x00412E70`, and protocol
   functions at `0x004501C0`, `0x00450640`, `0x0044F0C0`, and
   `0x0044FAD0`. Checked the register reply's data byte offsets against
   the instruction listing.
3. Compared the x86 layout with the published 64-bit driver-call
   reconstruction. Selected the reference's version-1 request format so
   the Python binding can run on 64-bit Python without reproducing the
   vendor tool's per-display version-2 structure.
4. Ran `python experiments/create_experiment.py ktdpisp_exe
   read_pegasus_memory` to initialize the new experiment. Used the local
   interpreter because this initializer is dependency-free and uv had a
   sandbox cache failure in the previous experiment.
5. Wrote `read_pegasus.py` with the fixed display ID, one Pegasus
   branch-ID probe per invocation, separate register and memory methods,
   and the requested address check and comment. Reviewed the source and
   packet calculations without executing or importing the reader.
6. Independently calculated the trailer request envelope and matched it
   to the earlier trace. Checked the reply checksum directly against
   `0x0044F0C0`, which excludes the three-byte GProbe prefix from the
   XOR. Kept the request version and output-field initialization aligned
   with the selected 64-bit reference.
7. Removed the loop that split memory reads after the user requested
   one command with a 128-byte limit. The reply parser's seven-bit DDC
   length covers three prefix bytes and two GProbe header bytes, leaving
   a maximum of 122 data bytes. Applied that limit at validation and
   kept the AUX transfers that receive the single reply. The reader
   remained unrun.
8. Rechecked the byte assignments in `0x0044FAD0`. The address is
   written most-significant byte first, followed by two zero bytes
   and the high and low bytes of the count. Confirmed that the
   `I2C_WRITE` transfer carries the GProbe read request. Changed a
   valid reply with a different data count to emit a warning and return
   the received bytes. Reviewed the change without running the reader.
9. Documented the 16-byte read-command frame and how the NVIDIA
   transport receives a larger reply in multiple AUX transfers.
10. Rechecked the NVIDIA AUX retry loop in KtdpIsp.exe at `0x0043CD60`.
    Its result-`2` path can make 11 attempts and calls a timer helper at
    `0x00438550`. Per user direction, reduced the Python reader to two
    attempts total for that result. The 5 ms delay is a Python experiment
    setting. Reviewed the change without running the reader.
11. Moved register and memory request construction into
    `prepare_aux_packet()` and simplified `gprobe_exchange()` to send
    the prepared packet, receive the reply, and validate the frame.
    Removed transfer tracing and JSON output. The working copy already
    used a 300 ms delay between attempts, so preserved that setting and
    updated the plan. Added offline tests with a mocked transfer method
    and fixed request and reply fixtures. Reviewed the source without
    executing the reader or tests.
12. Replaced the transport class with module-level `aux_` functions.
    `main()` binds the NVIDIA entry point through `aux_initialize()`
    and passes its transfer callable into the probe and GProbe readers.
    Updated tests to pass a mock callable directly and cover the branch
    probe. Reviewed the diff without executing the reader or tests.
13. Removed the fixed display ID after the user asked to use port
    probing for selection. Checked the NVIDIA headers and API reference
    for the connected-display enumeration interface. Added native branch
    ID probes for connected DisplayPort outputs, selected the first
    Pegasus App match, and printed the selection. Added mock discovery
    tests. Reviewed the diff without running the reader or tests.
14. The user ran `uv run --no-project python read_pegasus.py memory
    0x43FFEC 11`. Discovery read `Dp4320` on `0x80061082` and stopped
    because the reader only accepted `PEGGG`. Rechecked the saved branch
    table at `0x005BE9FC` and the device-info path through `0x00446BC0`
    and `0x004474B0`. The vendor assigns `Dp4320` the same Pegasus
    family and I²C destination as `PEGGG` and reaches the same trailer
    reader. Added `Dp4320` to discovery and covered the observed ID with
    a mock test. Did not rerun the reader or tests.
15. The user reported successful 16-byte GProbe memory reads from
    `0xFF0063` and `0xFF7704` on display `0x80061082`.
16. Implemented a range planner and a single-request block reader.
    Per user direction, limited requests to 100 bytes and kept that
    limit separate from the 122-byte framing ceiling. The planner splits
    at 64 KiB boundaries and the wrapper stops on a size mismatch. Added
    offline tests for planning, assembly, and early stop. Reviewed the
    changes without running the reader or tests.
17. Replaced the persistence TODO with `dump` and `export` commands.
    Kept the block plan independent of SQLite. The dump uses the plan
    and saved block keys to find missing work, commits verified blocks,
    and exports a binary and gap map. Export can also run separately
    without initializing NVAPI. Added an offline test covering failed
    and short blocks, export, and resume.
18. Moved SQLite connections, schema, and queries into `db.py`.
    Kept the per-block commit in the capture loop and passed saved
    blocks into export without a database cursor.
19. Made the database path explicit for `dump` and `export`.
    Moved export out of `run_capture()` and kept automatic export
    after a normal dump pass in the CLI. Export reads the saved range
    and block plan directly. Live reads still check the requested
    address range. Updated the offline capture test for the new CLI.
20. Addressed the reader TODOs. Export now computes gaps from stored
    block extents, and the block iterator skips opening the monitor
    connection when the capture is complete. Flattened the CLI parser
    declarations with a shared argument helper. Extended the offline
    tests for irregular saved extents and complete captures.
21. Moved connection initialization into the block loop and removed
    the empty-plan guard. The first block opens the connection and
    subsequent blocks reuse it. The offline test checks that each
    nonempty pass opens one connection and a complete capture opens none.
22. Moved the connection decision into `run_capture()`, where the
    missing-block list is already available. The block iterator again
    takes the initialized transfer callable directly.
23. Separated display selection from NVAPI initialization.
    `connect_pegasus()` returns the selected display ID, and the read
    helpers pass it explicitly to the transfer callable. The offline
    tests assert the display ID on register and memory transfers.
24. Removed the transfer callable from the upper-layer signatures.
    `connect_pegasus()` binds NVAPI on demand and returns only the
    display ID. GProbe exchange and reply collection call the
    module-level `aux_transfer()` directly. The offline tests patch
    that function at the transport boundary.
25. Reviewed the user's shared 30 ms GProbe reply delay and updated
    the two offline test assertions that still expected separate delays
    for register and memory reads.
26. Moved prefix, checksum, and inner length checks into a frame decoder
    called by the AUX reply reader. Kept request-opcode matching in
    `gprobe_exchange()`. Updated the frame test and added a case for
    a valid frame carrying the wrong reply opcode.
27. Renamed the AUX reply reader to `aux_read_gprobe_reply()` to
    reflect that it returns the decoded reply body.
28. Split I²C-over-AUX chunk reads into `aux_read_i2c()`. The GProbe
    reader assembles the raw frame and the exchange calls the separate
    decoder. Renamed device-specific discovery to
    `get_pegasus_aux_ids()` and updated the offline tests.
29. Renamed the branch ID reader to `read_aux_branch_id()`.
30. Extracted the NVIDIA binding and generic AUX operations into
    `dp_aux.py`, imported as `aux`. Windows reserves `AUX` as a
    filename even with an extension. Kept the branch ID reader,
    Pegasus discovery and GProbe logic in `read_pegasus.py`. Updated
    the offline tests to patch the transport in the new module.
31. Turned the single capture row into a run history and removed
    exact-parameter validation on resume. The first write migrates
    the existing capture row within a transaction and keeps all
    saved blocks. New requests cover only gaps in the requested range.
    Export clips saved blocks to the selected run's range. Added
    an offline regression test for migration and shifted-range reuse.
32. Removed the register-read CLI and opcode encoder after the user
    reported successful memory reads in the `0x0–0x400` region. Kept
    low addresses enabled and reject spans that cannot be represented
    by the request's unsigned 32-bit address field. Updated the packet
    fixtures and retained rejection of a reply with a different opcode.
33. Switched database captures to aligned 1 KiB pages. Each page uses
    the existing protocol block planner and is saved only after all
    subrequests return complete data. Failed pages are reported and
    skipped. Removed the block schema and migration code as requested.
    Updated the offline checks for alignment, page assembly, and resume.
34. Added a separate progress bar for `dump` after the user reported
    that the memory-read bar did not appear on the page capture path.
    It counts pages attempted in the current pass.
35. Kept the dump progress bar enabled when stderr is reported as
    noninteractive so the initial page count appears before a read
    completes.
