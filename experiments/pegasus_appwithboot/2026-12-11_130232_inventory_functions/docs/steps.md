# Steps

1. On 2026-12-11 JST, the user approved the function inventory for manual
   validation. Used the established Pegasus code and data map and prior
   Turbo186 control-flow findings. The earlier inventory had three
   one-byte entries inside FF fill, so the live listing is comparison
   evidence rather than ground truth.
2. Ran `.venv\Scripts\python.exe -B experiments/create_experiment.py pegasus_appwithboot inventory_functions --copy-helper project --copy-helper ghidra`.
   The initializer copied helpers from the preceding Splitter App
   experiment. Reused its verified image path and in-memory Turbo186 import.
3. Confirmed Ghidra's current program hash and pulled `list_functions` at
   offsets 0, 250, 500, 750, and 1000 with page size 250. The pages returned
   1,194 unique entries. Saved the names and addresses as the live baseline.
4. Ran `.venv\Scripts\python.exe -B <experiment>/inventory_functions.py 2> <experiment>/artifacts/inventory_stderr.log`.
   The first attempt stopped when Ghidra's decoder returned null for an
   undecodable address. Updated the script to record a decode failure at such
   exits and retried, routing diagnostic output to a second log.
5. The retry found 27 decoded call targets absent from the live listing.
   The startup-rooted set was too narrow because it stopped at the
   application's jump from `0x400047` to `0x4005AD`, an existing entry.
   Updated the independent call walk to enqueue destinations of direct
   unconditional boundary jumps without merging them into the caller's
   body. Reran with the same command and a final diagnostic log.
6. The final run generated 1,559 rows. Sampled `0x4001D2`, its two decoded
   callers, a known boot helper, and an FF-fill entry via read-only Ghidra
   queries. Found a third live reference to the unlisted function from a
   caller without a function owner, so documented that limitation of the
   decoded-body sweep. Saved the calls and responses.
7. Imported the review CSV in PowerShell to check address order and
   uniqueness, and compared every existing name with the paginated snapshot.
   Verified that all 1,194 names are present unchanged and that all 27
   unlisted direct-call candidates match a frame and far-return epilogue.
