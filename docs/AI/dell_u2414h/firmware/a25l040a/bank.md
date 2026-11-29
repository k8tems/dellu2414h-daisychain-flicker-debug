# Dell U2414H firmware bank organization

This document contains the bank-focused analysis extracted from
[`firmware.md`](firmware.md). The overview retains the reference image,
execution and vector context, main loop, interrupts, hardware-access
candidates, and general limitations.

## Migration provenance

This document was migrated from `xtw100_mojibake/docs/firmware/bank.md`.
Technical claims were retained; repository paths and device naming were
adapted for this project. Named scripts and artifacts that have not been
migrated are explicitly identified as legacy references.

Reference image:
`bin/dell_u2414h/firmware/a25l040a/original/A25L040A0-F.bin` (512 KiB),
SHA-256
`ab82e2c2141e88909d7596f48b28c089bbede84b6416301f8397e9f41ca89085`.

## Physical bank layout

The image divides exactly into eight aligned 64 KiB physical banks. Banks 0
through 6 contain programmed data; bank 7 is entirely `0xFF`.

| Bank | Physical file range | Programmed through (bank-relative) |
| ---: | ---: | ---: |
| 0 | `0x00000-0x0FFFF` | `0xE204` |
| 1 | `0x10000-0x1FFFF` | `0xD91E` |
| 2 | `0x20000-0x2FFFF` | `0xF24B` |
| 3 | `0x30000-0x3FFFF` | `0xF1D4` |
| 4 | `0x40000-0x4FFFF` | `0xDF55` |
| 5 | `0x50000-0x5FFFF` | `0xF38F` |
| 6 | `0x60000-0x6FFFF` | `0xB0B8` |
| 7 | `0x70000-0x7FFFF` | unprogrammed |

All seven programmed banks contain an identical prefix of `0x4100` bytes.
Their first differing byte is at bank-relative address `0x4100`.

## Bank switching

The 8051 program counter and direct call/jump operands are 16 bits wide, so
they can express only a logical address from `0x0000` through `0xFFFF`. The
firmware reaches more than 64 KiB of flash by keeping a separate current-bank
value in hardware. Calls and jumps continue to use ordinary 16-bit logical
addresses; the current bank determines which physical flash bytes appear at
the banked addresses.

A **bank selector** is the hardware register that holds this current-bank
value. Writing a number to it changes which physical flash bank the CPU sees,
without changing the program counter or the addresses encoded in subsequent
instructions. XDATA `0x1019` is the apparent hardware selector in this
firmware, while internal RAM `0x17` holds the software-visible current-bank
value. The selector routines at `0x3300` through `0x3370` write the constants
0 through 7 to both locations.

The working analysis model is:

```text
Logical CODE 0x0000-0x3FFF   common code
Logical CODE 0x4000-0xFFFF   content from the selected bank
XDATA 0x1019                 apparent current-bank selector
```

This model is sufficient for resolving calls and jumps. It remains unknown
whether the hardware literally switches only the upper window or swaps the
entire 64 KiB code space. Every programmed bank contains identical bytes below
`0x4100`, so both implementations behave equivalently for the observed
firmware. The `0x4000` boundary is therefore an analysis convention, not a
confirmed hardware boundary.

Bank switching affects code-memory mapping, not the entire machine. Internal
RAM, the stack, SFRs, and XDATA persist across a switch. The firmware exploits
this with a family of eight trampolines:

| Target bank | Trampoline | Selector routine |
| ---: | ---: | ---: |
| 0 | `0x080E` | `0x3300` |
| 1 | `0x0820` | `0x3310` |
| 2 | `0x0832` | `0x3320` |
| 3 | `0x0844` | `0x3330` |
| 4 | `0x0856` | `0x3340` |
| 5 | `0x0868` | `0x3350` |
| 6 | `0x087A` | `0x3360` |
| 7 | `0x088C` | `0x3370` |

The startup transfer to bank 1 is a representative example:

```asm
1AFE: MOV  DPTR,#0xAF86  ; logical destination
1B01: LJMP 0x0820        ; bank-1 trampoline

0820: MOV  A,0x17        ; current bank
0822: ANL  A,#0x07
0824: SWAP A             ; current bank N becomes N0
0825: PUSH A             ; low byte of restoration address 0x33N0
0827: MOV  A,#0x33
0829: PUSH A             ; high byte of restoration address
082B: PUSH DPL           ; low byte of destination
082D: PUSH DPH           ; high byte of destination
082F: LJMP 0x3310        ; select target bank 1

3310: MOV  R0,A
3311: MOV  A,#0x01
3313: MOV  DPTR,#0x1019
3316: MOV  0x17,A        ; update software current-bank state
3318: MOVX @DPTR,A       ; update apparent hardware selector
3319: MOV  A,R0
331A: RET                ; pop 0xAF86 and enter bank 1
```

The trampoline leaves two synthetic return addresses on the persistent
internal stack. The selector routine's first `RET` pops the requested banked
destination. When the banked routine later returns, it pops `0x33N0`, where N
is the caller's previous bank. That selector restores the previous bank and a
second `RET` resumes the original caller.

Call-site wrappers commonly have the form `90 xx xx 02 08 yy`: `MOV
DPTR,#destination` followed by `LJMP` to the appropriate trampoline. The
selector routines have the reusable AOB signature:

```text
F8 74 ?? 90 ?? ?? F5 ?? F0 E8 22
```

The legacy experiment
`xtw100_mojibake/20261125_235735_search_bank_selector_aob.py` searched the
complete reference image with the target-bank immediate, XDATA address, and
internal-RAM address wildcarded. It found exactly 56 matches: eight selectors
in each programmed physical bank 0 through 6, all resolving to XDATA `0x1019`
and internal RAM `0x17`. Physical bank 7 is blank and produced no match. These
repeated copies belong to the identical low-address prefix; they are not 56
distinct logical selector tables.

The stack-building prefix can independently be found with the current-bank
address, mask, and restoration-page constants wildcarded:

```text
E5 ?? 54 ?? C4 C0 E0 74 ?? C0 E0 C0 82 C0 83
```

The legacy experiment
`xtw100_mojibake/20261126_000524_search_bank_trampoline_push_aob.py` also found
exactly 56 matches: the eight logical trampolines at `0x080E` through `0x088C`,
duplicated once in each programmed physical bank. Every wildcard resolved to
internal RAM `0x17`, mask `0x07`, and restoration page `0x33`; every match was
followed by `LJMP` to the corresponding selector at `0x3300` through `0x3370`.
This independent structural match supports the complete trampoline-table
model.

### Cross-bank veneer table

The generic wrapper signature `90 ?? ?? 02 ?? ??` (`MOV DPTR,#destination;
LJMP target`) reveals a consecutive cross-bank veneer table from `0x08A4`
through `0x1B0F`. It contains 786 six-byte entries whose entry points run from
`0x08A4` through `0x1B0A`. Every entry targets one of the confirmed
trampolines, and every supplied destination is at or above `0x4000`.

| Target bank | Veneer entries |
| ---: | ---: |
| 0 | 273 |
| 1 | 92 |
| 2 | 86 |
| 3 | 155 |
| 4 | 19 |
| 5 | 45 |
| 6 | 116 |
| 7 | 0 |

The legacy experiment
`xtw100_mojibake/20261126_001306_search_dptr_ljmp_wrappers.py` records all 786
mappings from veneer entry point to `(target bank, logical destination)`. The
startup veneer at `0x1AFE` is therefore one entry in a compiler-generated
cross-bank call table, not a unique startup-only mechanism. The table is part
of the common low-address region and is duplicated byte-for-byte in physical
banks 0 through 6; only its base-`CODE` representation should be treated as
canonical in Ghidra.

### Ghidra labeling TODOs

- **TODO:** Determine how callers select veneer entries. Test the hypothesis
  that some call sites calculate `0x08A4 + 6 * index` (or an equivalent table
  offset) instead of encoding a direct call to a fixed veneer. Identify every
  direct and computed entry path, recover the source of the index/offset, and
  document the mapping from caller-visible function identifiers to veneer
  entry points. Do not assume all 786 entries are referenced in the same way;
  distinguish direct `LCALL`/`LJMP` references from indirect or stack-built
  transfers that Ghidra may not discover automatically.
- **TODO:** Generate a Ghidra script that reads the recovered veneer mapping
  and defines all 786 six-byte entries in base `CODE` as functions. Give each
  function a deterministic name containing its target bank and destination,
  preserve existing non-default names, and add references/comments describing
  the resolved banked target.
- **TODO:** Make base `CODE` (bank 0) authoritative for symbols and function
  definitions in the duplicated common region. Transfer useful labels and
  function definitions currently present only in `BANK_1_CODE` back to the
  corresponding base-`CODE` addresses when the bytes match. Do not blindly
  transfer upper-region symbols, where bank contents differ; keep those names
  bank-specific. The script should report naming conflicts instead of
  overwriting an existing non-default base-`CODE` symbol.

For disassembly, each physical bank should be represented as an overlay of the
same logical upper address range. Any upper-region call or jump must be
resolved using the bank value active at that point.

## Candidate logical memory map

The following facts are established by byte comparison and conservative
disassembly:

- The file contains eight physical 64 KiB banks.
- Banks 0 through 6 are programmed and bank 7 is blank.
- The programmed banks have an exact common prefix through `0x40FF`.
- The first bank-specific content is at `0x4100`.
- Vector-led decoding reaches no code at or above `0x4100`.

The following interpretation remains a hypothesis:

- A hardware-switched window may begin at the aligned address `0x4000`.
- The shared low region may be a fixed logical window, or it may merely be
  physically duplicated in every bank. Static byte comparison cannot
  distinguish these cases.
- The bank-specific upper regions appear to contain a mixture of executable
  code and data. Bank 1 at `0xAF86`, including the apparent main loop at
  `0xAFFA`-`0xB06C`, is the strongest identified execution target, but still
  requires validation with a bank-aware disassembly or runtime trace.

Do not treat `0x4100` as a proven hardware boundary. It is the first observed
byte difference, while `0x4000` is only a plausible aligned window boundary.

## Ghidra analysis model

For continued reverse engineering:

1. Import the legacy-derived bank image at
   `xtw100_mojibake/artifact/20261125_163819_analyze_bank_mapping.py/banks/bank_00_physical_0x00000.bin`
   as `8051:BE:16:default` at logical address `0x0000`. Reproduce or migrate
   the generating experiment before treating this as a path local to the new
   repository.
2. Do not concatenate the physical banks into one logical address space.
3. Confirm candidate SFR and XDATA accesses in real disassembly before naming
   registers or creating overlays.
4. Represent each required physical bank as an overlay of the logical CODE
   space. Bank 1 is anchored by the confirmed startup entry at `0xAF86`.
5. Recover additional cross-bank destinations from wrappers that load DPTR and
   jump to one of the trampolines at `0x080E` through `0x088C`.

## Investigation priority

First enumerate the call-site wrappers that feed the confirmed trampoline
table and map their banked destinations, then confirm the switched-window
boundary.

## Open questions

- Does XDATA `0x1019` directly drive the physical bank-selection hardware, as
  the complete 0-through-7 selector table strongly indicates?
- Does the switched logical window begin at `0x4000`, `0x4100`, or elsewhere?
- Is the common prefix mapped once by hardware or duplicated deliberately in
  flash?
- Which banked tables and routines participate in display, link, MST, text,
  font, or character-encoding behavior?
