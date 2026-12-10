# Indirect far-call pointer origins

The hash-verified PM25LD020 program saved in Ghidra contains **267 decoded
indirect far callsites**. There are 77 through 10 fixed offsets, 188 through
`BX`-relative operands, and two through a stack-local far pointer. These counts
describe the current saved listing. The earlier inventory saw 207 far
callsites in its saved listing. The current export records every matching
callsite, including sites Ghidra has not assigned to a function.

## Fixed slots

The startup copy covers `0000:0D00–1C3F`. The seven fixed slots in that
range receive four zero bytes from the dump. Their subsequent writers
point to code copied to data-segment buffers by `0x40004E`. That routine
loads source and destination far pointers and uses string moves.

| Fixed slot | Sites | Offset and segment stores | Pointer as installed | Flash source entry |
| --- | ---: | --- | --- | --- |
| `068E` | 1 | No explicit writer found | Unknown | Unknown |
| `0914` | 3 | No explicit writer found | Unknown | Unknown |
| `0E3A` | 6 | `408511`, `40850D` | `DS:0E4E` | `408A24` |
| `0E3E` | 36 | `40854D`, `408549` | `DS:0F20` | `4085F6` |
| `0E42` | 26 | `40856F`, `40856B` | `DS:0FF0` | `4086C6`, inside the block copied for `0E3E` |
| `0E46` | 1 | `4085AB`, `4085A7` | `DS:109C` | `40D9A8` |
| `0E4A` | 1 | `4085E7`, `4085E3` | `DS:145C` | `426641` |
| `1C2C` | 1 | `40E66D`, `40E669` | `DS:162C` | `40E0BF` |
| `1C30` | 1 | `40E69F`, `40E69B` | `DS:18A4` | `40E336` |
| `1C42` | 1 | `4013A3`, `40139F` | `FF00:00B4` on the observed registration path | Outside the imported image |

The five `0E3x/0E4x` stores are in the code beginning at `0x4084D2`.
The `1C2C/1C30` pair is populated by the routine at `0x40E60F`. It
advances the destination by the first copy length, `0x277`, and rounds
to a word boundary before copying the second block. The recovered
destinations are offsets in the writer's data segment. The table does not
claim those paths ran on a monitor.

The setter at `0x40138E` accepts a far pointer in two stack words and
writes it if either word is nonzero. Its saved caller at `0x402227`
pushes `FF00:00B4`, which resolves to `0xFF00B4` on the Turbo186.
The call through the installed pointer at `0x41E1EA` is guarded by a
zero check. The destination falls in the same region as the candidate
internal-ROM calls. Its implementation and role are unresolved.

The interrupt routine sets `DS = 0` at `0x400723`. Both `068E` and
`0914` are outside the startup copy. The operand scan found no
explicit write to either pair of words. The other occurrence of
`0x68E` is a `CS:[BX + 0x68E]` jump-table operand. Computed stores,
block copies, and code outside the saved listing remain possible
sources. No target value or peripheral-service role is established.

## Indexed and stack-local calls

The report includes the bytes and local disassembly around all 190 calls
in these two classes. For indexed calls, a nearby `BX` assignment is a
local clue and may lie on a different control-flow path.

- **`[0x2E58]`** appears as the nearby base load at 71 sites. The routines
  at `0x42D845` and `0x42D87D` store a caller-supplied structure pointer
  at `0x42D84B` and `0x42D88B`. Calls then select far-pointer fields from
  that structure, as at `0x42CEFE`.
- **`[0x1C4E]` and `[0x1C66]`** appear as the nearby base load at 42 and
  29 sites. The routines at `0x4086C6` and `0x4085F6` populate those
  globals from descriptor fields or clear them based on descriptor type.
  Those routines are the same flash code copied for `0E42` and `0E3E`.
  Related bases `1C54`, `1C56`, `1C6C`, and `1C6E` also have saved
  writer candidates in the export.
- **`[0x2AB6]`** is populated from list head `[0x0E2C]` or from the
  next-entry field at `+0x291`. At `0x42B627`, the selected object's
  `+7` field supplies a table base. The caller adds nine times the index
  and invokes the far pointer at entry offset `+4`. The list initializer
  at `0x42B95A` writes a caller-supplied first entry to `[0x0E2C]`.
- **Stack locals.** At `0x400361`, the caller copies 50 bytes from
  `4003:000E` (flash address `0x40030E`) to `SS:[BP-0x36]`, stores
  that address in `[BP-4]`, and calls it. The caller at `0x420BE9`
  instead copies the far pointer at offset `+0x157` in the structure
  addressed by `[0x1C4E]` into its stack frame and calls it if nonzero.

Six indexed calls carry the `0x26` ES override in their bytes. Use
that prefix when tracing their effective addresses because the operand
text in this export omits it.

The remaining indexed candidates and their nearest base assignments are in
the report. The static pass establishes several initializer paths and
structure layouts. It does not establish every indexed field's concrete
callee or which initializer branches run on the hardware. There was no
runtime capture.

[Machine-readable callsites and instruction contexts](../artifacts/pointer_slots.json) ·
[Prior startup-copy evidence](../../2026-12-08_204700_find_base_addr/docs/result_interpretation.md)
