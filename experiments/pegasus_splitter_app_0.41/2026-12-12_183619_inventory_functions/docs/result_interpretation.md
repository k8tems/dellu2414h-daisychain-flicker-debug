# Pegasus Splitter App 0.41 function inventory

Seven unlisted entries have evidence from both a matched frame and
reachable far-return epilogue and a direct call. Six are in IROM. The
seventh is in application flash at `0x40FC0E`, recovered by resolving
a switch table and calculating the near call with the encoded code
segment. The inventory covers 1,775 addresses, including all 1,558
function entries in the live baseline. No functions or references were
changed in Ghidra.
[Review CSV](../artifacts/function_review.csv) ·
[Inventory and targeted check](../artifacts/inventory.json) ·
[Live Ghidra queries](../artifacts/ghidra_spot_checks.json)

## Unlisted entries with call evidence

| Candidate | Call site | Reachable epilogue | Additional evidence |
| --- | --- | --- | --- |
| `0x40FC0E` | `0x411F39` | `LEAVE; RETF` at `0x410319` | Resolved flash switch case and `PUSH CS; CALL rel16`. |
| `0xFF0ABA` | `0xFF5272` | `POP BP; RETF` at `0xFF0AC7` | Direct far call. |
| `0xFF0C2A` | `0xFF1035` | `POP BP; RETF` at `0xFF0C7D` | `PUSH CS; CALL rel16` from the candidate at `0xFF1026`. |
| `0xFF0CC4` | `0xFF0DBD` | `LEAVE; RETF` at `0xFF0D15` | `PUSH CS; CALL rel16`. |
| `0xFF1026` | `0xFF113A` | `LEAVE; RETF` at `0xFF10AA` | Direct far call and IROM jump-table destination. |
| `0xFF388F` | `0xFF392E` | `LEAVE; RETF` at `0xFF38F7` | `PUSH CS; CALL rel16`. Also reached by jump-table slot `0xFF007B`. |
| `0xFF5EF9` | `0xFF51D3`, `0xFF51EA` | `POP BP; RETF` at `0xFF5F0B` | Two direct far calls. |

Live Ghidra contains no function at or enclosing any of the seven
addresses. The sampled bytes agree with the prologues, calls and
epilogues. The six IROM entries have no recorded incoming call references
in the live listing, although the imported bytes contain those calls.

### Why the flash sweep missed `0x40FC0E`

`CALLF` at `0x40ADA4` enters the dispatcher at `4057:C772` →
`0x411E72`. The dispatcher searches 13 words at `CS:CFCB` and takes
its near jump target from the adjacent table. Key `0x0001` selects
`CS:C7B1` → `0x411EB1`. Walking that case reaches `PUSH CS; CALL rel16`
at `0x411F38–0x411F3B`. The general sweep stops at the unresolved
indirect dispatch jump.

For the call at `0x411F39`, the next IP in segment `0x4057` is
`0xC83C`. Adding the signed displacement `-0x232E` gives `0xA50E`.
The Turbo186 address calculation gives
`(0x4057 << 8) + 0xA50E = 0x40FC0E`. The live reference points to
`0x41FC0E`, the immediate byte of `MOV AL,0` beginning at
`0x41FC0D`. The targeted check is stored separately from the sweep's
six automatic call matches.

## Function starts obscured by embedded strings

Three other flash matches have a corresponding reachable far-return
epilogue and sit inside existing Ghidra function bodies. At each current
entry, live bytes are printable text and null terminators up to the
prologue. This supports the later addresses as candidate starts for a
boundary repair. The sweep and sampled live references found no calls
to the later addresses.

| Current Ghidra entry | Candidate start | Bytes occupying the current entry |
| --- | --- | --- |
| `0x4084A1` | `0x4084AF` | Timestamp tail containing `Oct 21 2013`. |
| `0x42BABA` | `0x42BAD6` | Four format strings beginning with `T21=%x`. |
| `0x42BD05` | `0x42BD17` | Three format strings beginning with `SA %x`. |

## Pattern coverage

The strict match uses `ENTER` with nesting level zero and
`LEAVE; RETF`, or `PUSH BP; MOV BP,SP` and `POP BP; RETF`.
At least one matching reachable return is required.

| Automatic sweep cohort | Entries | Either prologue | Strict match |
| --- | ---: | ---: | ---: |
| Application flash, decoded direct call targets | 909 | 905 | 897 (98.7%) |
| IROM, decoded direct call targets | 152 | 132 | 99 (65.1%) |
| Application flash, listed entries without boundary conflicts | 1,344 | 1,292 | 1,276 (94.9%) |
| IROM, listed entries without boundary conflicts | 149 | 128 | 94 (63.1%) |

The IROM call-target cohort includes dispatch slots, which can have a
direct caller and still consist of a jump. The coverage figures describe
these observed groups. After setting aside the targeted flash recovery,
the sweep's prologue-and-return tier contains 114 further entries without
decoded direct-call support or a mapped startup, dispatch, or vector
role. Of these, 55 meet the strict epilogue test, including the three
flash boundary candidates above. The remaining 59 are all in IROM.
These entries and the boundary conflicts stay visible in the CSV for
review.

The isolated decoder follows direct flow, explores both outcomes of
conditional branches and records unresolved transfers. It uses the
live entry boundaries and verified raw captures, including the initial
vector slots as entry evidence. Unresolved indirect flow and code-segment
context can change which instructions are reachable, as the flash
switch case demonstrates.
