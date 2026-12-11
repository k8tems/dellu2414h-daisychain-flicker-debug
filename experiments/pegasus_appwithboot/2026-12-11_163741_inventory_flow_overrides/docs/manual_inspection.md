# Flow-override review

For actual calls whose continuation is hidden by `CALL_RETURN`, see the
[returning-call review](../../2026-12-11_165232_restore_call_continuations/docs/manual_inspection.md).

## Manual inspection

With Pegasus active, copy the [review script](../review_flow_overrides.py)
into the PyGhidra console. Each line is a complete console command.
You can also load the file in one command.

```python
exec(open(r"E:\Projects\dellu2414h-daisychain-flicker-debug\experiments\pegasus_appwithboot\2026-12-11_163741_inventory_flow_overrides\review_flow_overrides.py", encoding="utf-8").read())
```

Call `gen()` to visit the next site and print its currently installed flow
override. After the last site, `gen()` returns `None`. To print every
non-default override in the active program, run
`show_live_overrides(currentProgram)`. Both operations are read-only.

## Addresses

Ghidra has a stored `UNCONDITIONAL_CALL` reference at each of these sites,
while the instruction bytes encode a direct unconditional jump.
The manual review script can confirm whether there is an actual override
or just a call reference.

| Site | Encoded destination | Proposed action | Evidence |
| --- | --- | --- | --- |
| `0x400047` | `0x4005AD` | Clear call-style override | Application startup jumps into the application body after initializing RAM. |
| `0x40A249` | `0x40A3A0` | Clear call-style override | Branch into the same active frame. The target uses SI and DL and can reach the saved-register restore at 0x40A502. |
| `0x40A250` | `0x40A38E` | Clear call-style override | Branch into the same active frame. The target jumps onward to 0x40A4FB and restores DI, SI, and BP before RETF. |
| `0x43302D` | `0x43313F` | Clear call-style override | Shared error epilogue. The target clears AX then restores the DI and BP saved at 0x433007. |
| `0x43DFCF` | `0x400000` | Clear call-style override | Application handoff to 0x400000, with no return address pushed by the stub. |
| `0x43E000` | `0x43E928` | Manual review only | Boot dispatch-table jump; caller expectations and thunk semantics need review. |
| `0x43E005` | `0x43EC96` | Manual review only | Boot dispatch-table jump; caller expectations and thunk semantics need review. |
| `0x43E00A` | `0x43EBC1` | Manual review only | Boot dispatch-table jump; caller expectations and thunk semantics need review. |
| `0x43E00F` | `0x43E588` | Manual review only | Boot dispatch-table jump; caller expectations and thunk semantics need review. |
| `0x43E014` | `0x43E2E7` | Manual review only | Boot dispatch-table jump; caller expectations and thunk semantics need review. |
| `0x43E019` | `0x43E2EF` | Manual review only | Boot dispatch-table jump; caller expectations and thunk semantics need review. |
| `0x43E078` | `0x43EE44` | Manual review only | Boot fallback transfer; destination's return behavior needs review. |
| `0x43FFCF` | `0x43E01E` | Clear call-style override | Boot handoff to 0x43E01E, with no return address pushed by the stub. |

## Bulk application

With Pegasus active, run [apply_flow_overrides.py](../apply_flow_overrides.py)
from Script Manager if you accept the six clear actions. The script checks the
instruction bytes, default destination, and live override. It clears `CALL`
or `CALL_RETURN` to `NONE` and preserves any other override. If a site
already has `NONE`, the batch leaves its references alone.
The seven manual-only sites are outside the batch.

The batch was syntax-checked and compared to the reviewed rows. It has not been run.
