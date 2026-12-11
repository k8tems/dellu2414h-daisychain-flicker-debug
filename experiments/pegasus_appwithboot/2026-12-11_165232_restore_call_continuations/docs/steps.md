# Steps

1. On 2026-12-11 JST, the user clarified that the desired repair concerns
   real calls marked `CALL_RETURN`, such as `CALLF FF00:0063` at
   `0x41FB55`. The screenshot showed undefined bytes at `0x41FB5A`.
   Live Ghidra reported the caller's body ending at `0x41FB59` and raw
   memory showed `83 C4 06` at `0x41FB5A`, followed by a memory store.
   The prior experiment screened jumps, so created a follow-up for calls
   and retained the user's instruction to leave the bulk script unrun.
2. Ran `.venv\Scripts\python.exe -B experiments/create_experiment.py pegasus_appwithboot restore_call_continuations --copy-helper project`
   and copied the ignored path configuration. Captured all 85 live
   references to `0xFF0063` and the live function listing for
   `0x41FB1D`. The listing contains calls at both `0x41FB31` and
   `0x41FB55`, with a gap after each. The connector exposes references
   and instructions, while the screenshot establishes the override enum
   at the second call.
3. Ran `.venv\Scripts\python.exe -B <experiment>/inventory_call_continuations.py`.
   It found 115 raw call encodings and 84 live-referenced sites followed
   immediately by corroborated stack cleanup. Both calls in the example
   function qualify. Kept the batch limited to `FF00:0063` and made the
   live survey include all callees to surface other forms for review.
4. Verified the 84 review steps line by line with a mocked console,
   starting at the screenshot address. Parsed both Ghidra scripts and
   compared the apply table with the evidence without importing or
   running the apply script. No Ghidra changes were made.
