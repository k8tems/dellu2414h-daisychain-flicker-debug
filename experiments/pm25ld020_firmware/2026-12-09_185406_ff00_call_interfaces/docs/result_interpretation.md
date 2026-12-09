# FF00 call interfaces in the PM25LD020 firmware

The 256 KiB image contains **100 immediate far calls to 30 distinct targets**
in `0xFF0000–0xFFFFFF`. All 100 encode segment `FF00`. The user's listing
search, the live MCP cross-references, and an immutable read of the saved
Ghidra project agree on 80 sites. Reviewing instruction paths recovered 20
additional calls. Three apparent far jumps overlap other instructions. There
is no evidence of a direct far jump to this region in this image. The
[callsite inventory](../artifacts/callsites.csv) records each encoding and the
reason for its classification.

The clearest interface is `FF00:0063`, a diagnostic formatter called at
48 sites. Another four targets form a sequence around a BP-relative
scratch buffer. The strongest functional lead for the flicker investigation
is the formatter's references to HPD long-pulse handling and the adjacent
power-mode branches in the external firmware.

## How to read the interfaces

The table gives inputs in callee argument order, with the last word pushed
listed first. `far(seg:off)` means a two-word argument. A BP-relative
argument conveys the offset of a caller frame slot. Its linear address and
the callee's choice of segment depend on runtime context. `AX` in the output
column means the caller uses or propagates that register. An em dash means
no output was established in the reviewed callers.

Use the instructions to infer stack arguments. Ghidra sometimes prints
`0xff00` or a previous call's CS as an extra first argument. For example,
the decompilation of `004003C3` shows three arguments to `008D`, while
`004003D5` has two explicit pushes and a four-byte cleanup. Some function
bodies also end before the decompiler's reconstructed fallthrough, so lack of
a function owner is weak evidence about reachability.
[Caller instructions](../artifacts/saved_listing.json) ·
[Live decompilation](../artifacts/live_decompilation.json)

## Target-by-target inference

All offsets below are relative to segment `FF00`. Counts include recovered
calls. High confidence indicates a distinctive caller pattern or independently
decoded data. Medium means the proposed role fits several instructions or
contexts but the operation is still unclear. Low means the observations
support little beyond when the call runs or what it receives.

| Target | Sites | Observed inputs | Observed output | Likely role and confidence |
| --- | ---: | --- | --- | --- |
| `000F` | 1 | `([BP+8], [BP+A], [BP+6])`, three words | — | Alternate operation for mode 2 in a hardware-control wrapper. Nearby code writes `[0x9200]` and masks `[0x9204]`. Low. |
| `0063` | 48 | `(far(format), ...)`; confirmed with zero or one following word | No consistent AX use | Diagnostic formatter. NUL-terminated version strings, literal messages, and formats such as `Addr=%x` and `Cnt = %d` match the pushed inputs. The output transport is unresolved. High. |
| `0066` | 1 | `(mode=0 or 1, selector low byte, [BP+8], [BP+A])` | — | Companion operation to `000F`; dispatched from the same wrapper. Last two words may form a far pointer; their types are open. Low. |
| `006C` | 1 | `(0x60)` | — | Final startup setting at `00400554`, after bit clears at `0x9158` and `0x9858`. Low. |
| `007B` | 4 | `(2 / 1500 / 1800, 0, 0)` | — | Delay or timing service candidate. Called around diagnostic output and after the power-on path at `004037DA`. Time units and the two zero fields are open. Medium. |
| `0081` | 1 | No explicit stack arguments | — | First operation in the service loop at `0040067A`, before testing `[0xE00]`. Low. |
| `0087` | 3 | No explicit stack arguments | AX | Counter or tick getter. Two wrappers pass AX through; `004052FE` saves it, compares its distance from a prior sample against 200, and saves the new sample. Medium. |
| `008A` | 4 | `(0, far(context), 0xC200, 1, 0x0109, DS)`, seven words after expanding the pointer | — | Applies or attaches a configuration to the same context pointer used by `008D` and `0090`. The final two words could be `DS:0109`. The roles of the remaining words are unclear. Medium. |
| `008D` | 3 | `(far(context))`, `08F0:D180` or `019B:FCC0` | — | One of two related configuration steps. Typically runs before `0090`, but the recovered power-on path reverses the order. Medium. |
| `0090` | 5 | Same far pointer as `008D` | — | Companion configuration step, seen before `008A` and also used without `008D`. Medium. |
| `0093` | 1 | No explicit stack arguments | — | First call in the startup configuration wrapper before `7989` and the `008D/0090/008A` sequence. Low. |
| `009C` | 1 | `(0, selector low byte)` | — | First stage in `00403274` before `53C6(3)` and the callback-related `00AB`. Low. |
| `00A5` | 1 | No explicit stack arguments | — | Service-loop branch when `[0xE00] == 0`; the other branch calls in-flash `00402690`. Low. |
| `00A8` | 1 | No explicit stack arguments | — | Common service-loop stage after either branch. Low. |
| `00AB` | 1 | `(far(4032:0CAC), selector low byte)` | AX, tested against zero | Callback-related operation. The far address resolves to a real in-flash routine at `00403EAC`. It could register or invoke the routine. Medium. |
| `00B1` | 1 | `(far(4040:00C4))` | — | Likely installs or supplies a callback before interrupts are enabled. The pointer lands on the routine at `004040C4`, which reads a byte through a far pointer and dispatches on it. Medium. |
| `05A7` | 1 | No explicit stack arguments | — | Fourth operation in the five-call startup initialization sequence. Low. |
| `0617` | 1 | No explicit stack arguments | — | Third operation in the same sequence. Low. |
| `0D17` | 4 | `([BP+6], mode, frame_buffer_offset, selector, flag, channel)`; 12-byte cleanup | — | Main operation on the scratch buffer. Mode derives from `flags & 3`, the separate Boolean from the inverse of bit 2, and the channel also indexes an application pointer table. Medium for the operation, high for argument layout. |
| `0FF2` | 2 | `(0x0824, far(callback), 0, 0)`; callbacks `4024:02A3` and `4024:0355` | — | Likely supplies a callback and fixed context or selector. Both pointers land on buffer-handling entry points at `004026A3` and `00402755`. The second call operates in a branch that enables one of two paired register blocks. Medium. |
| `116E` | 2 | `(frame_buffer_offset, selector, channel)` | No return consumed | Prepares the scratch buffer or its channel state before `0D17` on the mode-1 path. Writes by the ROM body are inferred from the pointer flow. Medium. |
| `11D4` | 2 | `(frame_buffer_offset or 0, selector or 0, channel)` | — | Later stage that receives the buffer on the mode-0 path or two zero words on the mode-1 path. A consume/commit operation is plausible. Medium. |
| `1233` | 2 | `(0, channel)` | — | Common final stage following `11D4`. Both wrappers explicitly zero AX afterward, so their zero result does not establish the ROM return. Medium. |
| `1251` | 2 | `(0)` then `(1)` | — | Per-index initialization. Call pair follows writes to the first two `0x8100` descriptor blocks. Which subsystem the index drives is open. Low. |
| `23A0` | 1 | No explicit stack arguments | — | Second operation in the five-call startup sequence. Low. |
| `53C6` | 1 | `(3)` | — | Intermediate step between `009C` and `00AB`. A delay or mode selector is possible. Low. |
| `63AD` | 1 | `(0)`; SI has just been set to `0x6000` | — | First ROM call in `0040040E`. SI may be a live-in pointer, or the caller may preserve it for later stores. Low. |
| `7989` | 2 | No explicit push at `004003CA`; `PUSH 0` and `POP CX` at `00400406` | — | Brackets the configuration sequence. The stack usage differs across the two sites, so a fixed prototype remains open. Low. |
| `7DCD` | 1 | No explicit stack arguments | — | Fifth operation in the initialization sequence before the in-flash configuration wrapper. Low. |
| `7FDF` | 1 | No explicit stack arguments | — | First operation in the sequence, after the caller stores `08F0:D180` as two words at `[0x654]:[0x652]`. Low. |

## What the local arrays are doing

- **A shared stack buffer is confirmed.** `004026A3` allocates 16 bytes
  with `ENTER 0x10,0` and takes `LEA [BP-0x10]`. `00402755` allocates
  24 bytes and uses `[BP-0x18]`. On one branch `116E` receives the
  buffer before `0D17`; on the other branch `0D17` receives it first and
  `11D4` receives it afterward. In the 16-byte wrapper there are no local
  stores to the buffer before its first ROM consumer on either branch. The
  observed interface therefore supports ROM-managed scratch or output data.
  The precise layout and minimum capacity are unknown.
- **A separate application buffer is edited in the 24-byte wrapper.**
  The code indexes a pointer table at `0x626` by the channel argument.
  Depending on the selector it edits individual bytes or loops over fields
  before `0D17`. That buffer and the BP-relative buffer have different
  origins. The local edits show application-side data preparation around
  the ROM calls, but do not establish that the edited bytes are themselves
  stack-local.
- **Startup populates fixed storage.** `0040040E` writes through SI at
  offset `0x6000` and fills descriptor fields at `0x8100–0x8126`. It
  then calls `1251` twice with indices and `0FF2` with a callback and
  `0x0824`. These writes do not use a BP-relative frame, and those calls
  do not explicitly receive `0x6000`. The earlier `63AD` call occurs
  before the writes.
- **The dominant group uses format strings.** `0063` has no demonstrated
  array interface. For example, `0040453F` passes `4040:0388` plus a
  computed RX port value, and `0040478F` passes `4040:042C` plus a
  count from a frame byte. Those pointers resolve to ` RX Port Number  %X`
  and `Cnt = %d`. The power-mode code also passes actual HPD diagnostic
  strings, including `HPD_HpdLongPulse...3` at `4032:0503`.
  The recovered `004147AA` call likewise passes the format
  `PowerHandlerState_e = %d`, while `0042BA05` prints a build timestamp.
  [String and byte evidence](../artifacts/argument_evidence.json) ·
  [Additional spot checks](../artifacts/followup_checks.json)

## Coverage limits

The direct-call scan included all byte offsets in the canonical image.
The saved listing also contains 208 computed calls, including 207 far
ones, with no saved computed reference into the region. Of those, 63
use a direct DS displacement with no register index. The seven pointer
slots covered by the startup copy contain zero initial values. The
remaining slots and register-indexed operands can depend on runtime
state. A decoded `PUSH 0xFF00` at `00402221` goes to an in-flash
routine; the other decoded scalar matches are masks. This does not
resolve dynamic dispatch or prove that runtime calls stay within flash.
[Initial pointer words](../artifacts/indirect_slots.json) ·
[Saved references and computed calls](../artifacts/saved_listing.json)

The ROM is still unmapped in the analysis project. The offset spacing and
call patterns are compatible with smaller public entry points and larger
internal routines, but they do not establish the location of any jump table
or the bodies of the callees. No firmware, Ghidra database, or monitor
hardware was modified.
