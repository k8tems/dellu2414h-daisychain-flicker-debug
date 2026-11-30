# Result interpretation

Status: completed draft

## Outcome

Opcode `0x09` is definitively handled by case 9 of
`recv_opcode_dispatcher` at `0x08001F20`. The case occupies the control-flow
region `0x08001FDE..0x0800203E` and implements two probes in sequence:

1. a serial-flash identification probe using command `0x9F`; and
2. if that fails, a software-driven two-wire/I2C-like serial-memory probe that
   detects address behavior and capacity.

The original two-layer estimate would not have been enough for semantic
closure. Two layers reach the probe wrappers, but the first path's `0x9F`
transaction and the fallback path's address-alias test occur deeper. The
longest meaningful path recovered here is four call layers below the
dispatcher.

## Case 9 control flow

Case 9 performs these steps:

1. Set shared command state active and initialize its transfer limit to
   `0x80`.
2. Copy the first `0x20` request bytes into shared state at `0x200005D8`.
3. Install the first function table through `0x08003710`.
4. Call table slot 0 (`0x08003156`) with request byte `0x10`, the documented
   speed index.
5. Call table slot 3 (`0x08003624`) with the response buffer.
6. If that probe returns zero, install the fallback table through
   `0x080042D4`, initialize it through slot 0 (`0x08003CAE`), and probe through
   slot 3 (`0x0800422A`).
7. If both probes return zero, explicitly write zero to response byte 4.

The relevant call sites are preserved in
`artifacts/opcode_9_ghidra_snapshot.json`.

## First probe: serial-flash ID

The first table's slot 3 target, `0x08003624`, clears the first four response
bytes, polls a status operation until it returns zero, and requests three ID
bytes. The ID helper at `0x080031FC` sends command byte `0x9F` and copies the
next three received bytes into the response buffer.

The probe rejects both `0x000000` and `0xFFFFFF`. Any other three-byte value is
accepted: the function writes `1` to response byte 4 and returns success.
Thus the response layout agrees with the desktop client:

| Response field | Value on first-probe success |
| --- | --- |
| Bytes `0..2` | Three bytes returned by command `0x9F` |
| Byte `3` | Zero from the initial four-byte clear |
| Byte `4` | `1`, the desktop client's JEDEC-ID result type |

The status helper at `0x080031CC` uses command `0x05` and tests bit 0 of its
second received byte, consistent with polling a serial-flash busy/status bit.

## Fallback probe: serial-memory capacity

The fallback table's slot 3 target, `0x0800422A`, sets response byte 4 to `2`
before probing. Its helpers generate start and stop conditions, transmit bytes
bit by bit, and sample acknowledgement. The observed address bytes are
`0xA0`, `0xA1`, `0xA2`, and `0xA3`, supporting a two-wire/I2C-like serial
memory interpretation.

The probe first distinguishes device-address responses. It then tests address
aliasing at offsets `0x2000`, `0x8000`, and `0x10000`. The alias-test helper
reads bytes at address zero and the candidate offset, writes a distinguishing
value, checks whether the locations alias, and restores the original data
before returning.

Possible capacity values written to response bytes `0..3` include `0x100`,
`0x400`, `0x2000`, `0x8000`, and `0x10000`. Response byte 4 remains `2`, which
matches the desktop client's size-only result branch.

## Request and response fields

| Field | Firmware use in case 9 |
| --- | --- |
| Request byte `1` | Selects opcode 9 |
| Request bytes `0..31` | Copied into shared descriptor/state storage |
| Request byte `0x10` | Passed to each probe family's initialization/speed function |
| Response bytes `0..2` | Serial-flash ID on first-probe success |
| Response bytes `0..3` | Capacity value on fallback success |
| Response byte `4` | `1` for ID, `2` for size/capacity, `0` if both probes fail |

No opcode-9 path recovered here assigns result type `3`. Its meaning therefore
remains unresolved and may originate in another firmware revision or a path
not exercised by this dispatcher.

## Depth assessment

Counting `recv_opcode_dispatcher` as depth zero:

```text
depth 0  recv_opcode_dispatcher
depth 1  table installer / descriptor copy
depth 2  selected probe wrapper
depth 3  ID transaction or capacity-probe helper
depth 4  low-level transfer / alias-test operations
```

Two layers are enough to identify the broad split between the two detection
families, but not enough to establish the actual commands, validity tests,
capacity algorithm, or data-preservation behavior. Four layers was the useful
bound for this case.

## Evidence and reproducibility

- `analyze_opcode_9.py` validates the canonical firmware size and SHA-256,
  cross-checks function metadata available in the prior IRQ graph, and renders
  deterministic evidence.
- `artifacts/opcode_9_ghidra_snapshot.json` preserves the captured program
  identity, case-9 call sites, resolved table targets, and function metadata.
- `artifacts/opcode_9_handling.json` contains the structured interpretation.
- `artifacts/opcode_9_handling.txt` is a compact review summary.

The canonical input is 131072 bytes with SHA-256
`4a41014bcb542dfff5fc09bdfee01f5f61e72b8fbf3ef6ef872eda75de3f9bfb`.

## Limitations and open questions

- Function names other than `recv_opcode_dispatcher` are Ghidra-generated
  placeholders; semantic descriptions are analyst interpretations.
- The fallback bus is described as two-wire/I2C-like because of its signaling
  and address bytes; exact supported device families were not assigned.
- The relationship between the copied request descriptor's algorithm/variant
  bytes and this fixed first-then-fallback detection sequence needs comparison
  with other commands, especially opcode 7.
- Result type `3` is not produced by the opcode-9 paths recovered here.
- This was static analysis only. No command was sent to hardware and no target
  memory was modified.
