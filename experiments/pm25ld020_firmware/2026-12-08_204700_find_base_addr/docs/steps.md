# Steps taken

1. Read the repository project and experiment guides, hardware inventory,
   STDP4320 notes, and prior binary analysis. The previous analysis found a
   boot jump to 4000:0000 and a later jump that appeared to land mid-instruction
   under a flat 0x40000 mapping. That discrepancy prompted an independent
   test using many far references.
2. Read REAMDE.md and sampled the existing instruction and function gap CSV
   exports. The previous gap-matching attempt reported sparse consecutive
   matches. The CSV still has absolute far destinations and source offsets,
   so validate the raw encodings and test direct destination alignment.
3. Checked the open program through Ghidra MCP get_program_info after the
   user reported the connection was available. It matched the recorded
   SHA-256 and showed x86:LE:16:Real Mode at import base 0000:0000. Treat that
   base as the import setting and use the listing as a file-offset reference.
4. Added the PM25LD020 input to the experiment-local filesystem helper and
   INI. Ran score_image_bases.py using the repository .venv Python. The first
   validation compared the literal encoded far pointers against Ghidra's
   displayed segment and offset. It accepted only 13 rows. The startup jump
   exposed the reason: Ghidra displayed 4000:02AA for encoded 4003:027A, which
   are aliases under standard x86 arithmetic.
5. Changed the CSV check to compare equivalent standard x86 destinations,
   while keeping the raw segment and offset for the mapping experiment.
   Reran the script. All 631 rows passed. Scoring conventional linear bases
   against the exported entry offsets revealed three unusually strong bases
   rather than one. The matches at each base came mainly from one raw
   segment, so grouped the call targets by raw segment.
6. Compared the three segment groups. Their matched function offsets
   implied file starts of 0x5700, 0x13D00, and 0x21100 for segments 4057,
   413D, and 4211 respectively. Each fits an eight-bit segment shift relative
   to segment 4000. Looked for an independent account of the addressing
   rule and found it in a [GProbe development write-up](https://zeromips.org/posts/2023-11-18-gprobe/)
   and [radare2's GProbe documentation](https://github.com/radareorg/radare2/blob/master/doc/gprobe.md).
7. Checked the predicted startup destination at file offset 0x057A in
   Ghidra. Ghidra did not have a function defined there, so used read_memory.
   Compared with the conventional target, 0x02AA, inside the TEST immediate.
   Disassembled the predicted far-call destination at 1000:40C4 and used
   read_memory at 3000:013C to confirm the end of the startup data copy.
   Saved the successful [MCP responses](../artifacts/ghidra_mapping_checks.json).
8. Added the eight-bit model and reproducible startup checks to the script.
   Reran it with the repository .venv Python. Compared all 631 revalidated
   references with both shifts and checked the startup copy against the
   exact transition to erased bytes. [Machine-readable score](../artifacts/base_scores.json)
9. Reran the analysis from the experiment directory with
   `& ..\..\..\.venv\Scripts\python.exe score_image_bases.py` to check the
   documented workflow. Asserted the counts, five sampled transfer
   destinations, and initialized-data boundary. Compared every recorded MCP
   byte sample with the raw dump at its base-zero offset. All checks passed.

## User’s retrospective

> **`#my-mistake`** I manually checked far-jump destinations assuming a base
> of `0x40000`. The targets didn’t line up with the disassembly, so I tried
> to recover a constant offset by comparing gaps between Ghidra-defined
> functions with gaps between far `CALL` and `JMP` destinations.
>
> When I checked the Turbo186 calculation, I shifted the image’s base segment
> `0x4000`. The jump encodes `4003:027A`, so the segment to shift is `0x4003`.
> That gives CPU address `0x40057A`. **The correct jump destination in the
> file is `0x057A`**, where the function prologue starts.
