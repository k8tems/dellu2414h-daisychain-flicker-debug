# Annotate Pegasus debug formatter arguments

Inventory references in the live Pegasus Turbo186 program and reconcile
them with a byte scan of the canonical 262,144-byte image
`Pegasus_AppwithBootCode_0.60.21.40.bin`. The configured project helper
validates SHA-256
`15f27571fea01fd96b778f41127d6fb1f948607cc7ad56d7ca890808bda2e04a`.

Capture live Ghidra reference and function snapshots. Decode the same bytes
with an in-memory Ghidra Turbo186 program and trace incoming stack setup.
For each path, establish the offset, segment, and additional argument words
where evidence permits, and read the NUL-terminated format in the image.
Record unresolved paths and keep decoded code distinct from raw hits.

Preview argument pre-comments and quoted end-of-line format comments in
matching path order. Apply corroborated comments to the live program only
after review. Preserve unrelated annotations. Keep the snapshots, trace,
proposal, and application evidence under `artifacts/`.

Use the project helper from the Pegasus call continuation experiment and
the Ghidra loader from the Pegasus flow override inventory. Run the
inventory with the repository Python environment, PyGhidra, and the locally
configured Turbo186 language.

1. Run `inventory_arguments.py` to build the stack and pointer evidence.
2. Run `review_arguments.py` to produce the paired comment manifest.
3. Verify the highlighted live site, then run `verify_comments.py` to
   exercise the native comment transaction against an in-memory program.
4. Paste `apply_comments_inline.py` into the PyGhidra console for the full
   batch. It calls `apply_comments.py` on the active program. The batch
   checks instruction bytes, preserves existing notes, and records both
   comment types after readback.
