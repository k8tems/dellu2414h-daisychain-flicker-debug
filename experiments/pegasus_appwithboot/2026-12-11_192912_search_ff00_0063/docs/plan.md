# Search for code backing FF00:0063

## Objective and hypothesis

Search the Pegasus and Dell U7 firmware images for a jump table that could
back the Turbo186 far-call target `FF00:0063` (CPU address `0xFF0063`).
Pegasus callers pass diagnostic format strings to this entry, including
`Sig OK` from the flash bootloader before the application starts.

The working hypothesis is that the low aligned `FF00` targets are
three-byte near-jump stubs that dispatch to longer routines. All 18 reported
targets from `0060` through `00B1` are multiples of three. The
`0066–006C` gap leaves room for an unreferenced slot at `0069`.
`000F` is also aligned. `018D`, `05A7`, and `0617` are off-grid
and may follow a different layout. A near jump preserves `CS=FF00`,
so its immediate destination would be in the same CPU segment.

Both the stubs and some handlers may already be available in internal ROM.
The Pegasus boot trace calls `FF00:0063` without a resolved prior write
into `0xFFxxxx`. This experiment tests the narrower alternative that a
contiguous copy or alias of the table exists somewhere in either raw image.
There is no ROM dump or verified mapping for the target window.

## Inputs and provenance

- Pegasus `Pegasus_AppwithBootCode_0.60.21.40.bin`, 262,144 bytes,
  SHA-256 `15f27571fea01fd96b778f41127d6fb1f948607cc7ad56d7ca890808bda2e04a`.
- Dell U7 `PM25LD020_C.bin`, 262,144 bytes, SHA-256
  `3ef10551ba65d2f060e6bd3592276b1510cf98638ff63b5295151072bdc969d6`.
- Copy the project path helper and configuration schema from
  `2026-12-11_173821_annotate_debug_printf_arguments`. Use configured
  inputs and validate both hashes before searching.
- Use the [Pegasus boot trace](../../2026-12-11_123852_trace_boot_ff00/docs/result_interpretation.md)
  for boot context and the [FF00 call observations](../../../../docs/AI/firmware/pm25ld020/STDP4320_ROM.md)
  for the Dell context. The working offset list comes from the user's
  observations in the firmware discussion.

## Method and outputs

1. Run `search_table.py` using the repository Python environment. Record
   exact immediate far-call encodings to `FF00:0063` as raw landmarks.
2. Search every byte position that can be the `0063` slot of a contiguous
   table. Test `E9 rel16` and, separately, allow three-byte slots built
   from `EB rel8` plus a common padding byte. Score the 18 reported
   offsets. Do not require a jump at unreferenced slots.
3. Resolve candidate jumps with 16-bit IP arithmetic and report the
   destination bytes when they exist under the contiguous mapping.
   Compare anchored candidates with the strongest unanchored pattern.
   Look for repeated slot matches and plausible handlers, especially for
   `0063`. Treat isolated opcode hits as weak evidence.
4. Save the per-image candidate histograms, top locations, and raw
   call landmarks in `artifacts/search.json`. Record actual commands
   in `docs/steps.md` and interpret the strongest results in
   `docs/result_interpretation.md`.

This is a static, read-only search. It uses standard-library Python and
needs no Ghidra session or connected monitor. A negative result applies
to the tested encodings and raw contiguous layout.
