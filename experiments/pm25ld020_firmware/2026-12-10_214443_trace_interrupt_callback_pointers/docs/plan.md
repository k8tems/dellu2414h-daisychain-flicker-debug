# Plan: Trace Interrupt Callback Pointers

## Experiment identity

- Group: `pm25ld020_firmware`
- Name: `trace_interrupt_callback_pointers`

## Objective

Determine who populates the far-pointer slots at `0000:068E` and
`0000:0914` in the PM25LD020 firmware and where the pointers lead.
Test whether either target is code that services a peripheral.
Inventory the other decoded indirect far calls in the same program,
trace every fixed slot, and investigate indexed and stack-local pointer sources.

## Hypotheses and acceptance criteria

- The external-flash application may write the pointers through a computed
  address, a registration routine, or a block copy.
- Boot or runtime code outside the external-flash image may populate them.
  Either slot could also stay zero in the observed configuration.
- Resolve each slot independently. Record the writer or initializer and both
  pointer words when they can be established. Decode the destination using
  Turbo186 addressing and classify it from the mapped code or runtime
  evidence. Classify a target as a peripheral service routine only if the
  target code or a trace establishes that role. An address outside the flash
  image by itself leaves the target unresolved.

## Canonical inputs

- User-identified U7 dump
  `bin/dell_u2414h/firmware/pm25ld020/PM25LD020_C.bin`, 262,144 bytes.
  SHA-256 `3ef10551ba65d2f060e6bd3592276b1510cf98638ff63b5295151072bdc969d6`.
  See the [U7 hardware inventory](../../../../docs/AI/dell_u2414h/hardware.md#u7)
  for provenance. The Turbo186 analysis maps it at `0x400000–0x43FFFF`.

## Source experiment

- [Far-call inventory](../../2026-12-09_185406_ff00_call_interfaces/docs/result_interpretation.md)
  and its [pointer-slot artifact](../../2026-12-09_185406_ff00_call_interfaces/artifacts/indirect_slots.json).
  Both slots have an unknown startup value in that artifact.
- [Saved listing](../../2026-12-09_213524_segments_4000_to_4004_functions/artifacts/listing_evidence.json)
  for the interrupt handler. It sets `DS = 0` at `0x400723`.
  The guarded calls through `[0x0914]` are at `0x40075A`, `0x4007B3`,
  and `0x40080D`. The guarded call through `[0x068E]` is at `0x40083E`.

## Copied helpers

The `project` and `ghidra` helpers came from the
[function coverage audit](../../2026-12-10_210953_function_coverage_audit/docs/plan.md).

## Scripts and execution order

1. Use the saved listings to verify the segment, pointer layout, and all
   four callsites. Check whether `DS` stays zero after earlier callbacks.
   Use `0x0E3E` as a comparison slot if an application writer can be verified.
2. Run `trace_pointer_slots.py` against the saved program. It inventories
   decoded indirect far calls, checks initial bytes for fixed slots covered
   by the startup copy, and exports candidate references and instruction
   contexts. Review overlapping writes to both halves of each fixed slot.
   Check startup clearing, copies, and register-relative stores whose
   destinations can be resolved. For indexed callsites, trace table bases and
   their assignments, and record unresolved entries separately.
3. Follow any pointer values to their destinations using
   `(segment << 8) + offset`. Check the external-flash range first, then
   compare out-of-image addresses with the
   [internal ROM evidence](../../../../docs/AI/firmware/pm25ld020/STDP4320_ROM.md).
   Inspect mapped target code for evidence of peripheral access.
4. If static evidence leaves a slot unresolved and a read-only runtime
   capture is available, record both words after startup and when the
   handler is reached. If write tracing is available, record the first
   writer and subsequent changes with instruction addresses. Record the
   monitor configuration and interrupt conditions for any capture.

## Environment requirements

Use the hash-verified dump, saved evidence, and Ghidra with
`x86:LE:16:Turbo186` for read-only static analysis. Set the local INI files
using the adjacent examples. Run with PyGhidra 3.2.0 using
`python -B trace_pointer_slots.py --ghidra-install <path> --java-home <path>`
from this experiment, or use the script's repository-relative path.
Runtime observations depend on access to a suitable trace or debugger.

## Expected outputs

Generated reports, logs, extracted files, intermediate files, and snapshots
must be written under `artifacts/`.

Record the callsites, candidate writers, pointer words, decoded targets,
and evidence for each classification in a TSV or JSON artifact. Record
actions and decisions in `docs/steps.md` and summarize executed checks and
remaining questions in `docs/result_interpretation.md`.

