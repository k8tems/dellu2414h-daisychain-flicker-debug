# Result interpretation

Status: completed draft

## Outcome

The mapped 64 KiB firmware contains two little-endian encodings of
`0x40006000`, at flash addresses `0x0800072C` and `0x0800EE98`. Ghidra reports
two read references to `0x0800072C`, from instructions `0x08000602` and
`0x0800065A`. The second occurrence has no Ghidra references and lies within
programmed data near the end of the image; it is not treated as evidence of a
PMA access without additional corroboration.

The referenced literal is shared by two low-level functions:

| Function | Recovered role | PMA direction |
| --- | --- | --- |
| `0x080005EC` | Copy an endpoint's received payload from PMA into ordinary SRAM and return the received byte count | PMA to SRAM |
| `0x08000642` | Copy an SRAM payload into an endpoint's PMA transmit buffer, set its byte count, and make transmission ready when needed | SRAM to PMA |

Both functions derive the endpoint-specific PMA buffer from the endpoint
buffer-descriptor table. Therefore, searching only for literal addresses of
individual packet buffers would miss the actual endpoint buffers: their
offsets are read from descriptors and added to the fixed PMA base at runtime.

## PMA receive helper at `0x080005EC`

The first parameter's low nibble selects the endpoint. The function obtains
the endpoint RX address and received-byte count from that endpoint's buffer
descriptor. It masks the count to ten bits, calculates the hardware PMA
address from `0x40006000 + 2 * descriptor_address`, and copies halfwords from
PMA into contiguous SRAM.

The disassembly makes the STM32 PMA spacing explicit: instruction
`0x0800061E` performs a halfword load and advances the PMA-side pointer by four
bytes, while the SRAM destination advances by two bytes. After the copy, the
function calls `0x08000352` with mask `0x3000` to update the endpoint status.

## PMA transmit helper at `0x08000642`

This function uses the endpoint TX address from the buffer descriptor and
calculates `0x40006000 + 2 * descriptor_address`. It copies source halfwords
from contiguous SRAM into PMA using four-byte PMA-side spacing, records the TX
byte count in the descriptor, and updates the endpoint TX status unless it is
already in the expected ready state.

## Shallow packet-flow trace

The endpoint 4 command path is:

```text
USB IRQ 0x080006B6
  -> EP4 callback 0x08000B44
  -> endpoint handler 0x08002704
  -> PMA RX copy 0x080005EC into an SRAM command buffer
  -> command interpreter 0x08001F20
  -> optional PMA TX copy 0x08000642 to endpoint address 0x85
```

`0x08001F20` is the first clearly application-level interpreter on this path.
It dispatches on the byte at offset 1 of the received SRAM command buffer.
Observed switch values are `1`, `2`, `3`, `4`, `5`, `7`, `8`, `9`, `10`,
`11`, and `12`. Its handlers include fixed helper calls and calls through a
function table. A deeper interpretation of every command case is outside this
experiment's shallow-trace scope.

The endpoint 5 streaming receive path is:

```text
USB IRQ 0x080006B6
  -> EP5 callback 0x08000B4E on firmware event 2
  -> stream handler 0x08002734
  -> PMA RX copy 0x080005EC into an SRAM accumulation buffer
  -> unresolved configured consumer callback
```

`0x08002734` accumulates transfers larger than one 64-byte USB packet before
calling a function pointer. The experiment preserves that indirect consumer
as unresolved rather than assigning a speculative target. EP2's callback at
`0x08000B24` delegates to the same streaming receive/transmit handlers.

## Comparison with the prior USB IRQ experiment

The answer is reassuring: both direct users of the PMA literal are already in
the reachable inventory from
`2026-11-30_152846_usb_irq_call_graph`.

| Function | Prior graph depth |
| --- | ---: |
| `0x080005EC` PMA RX copy | 3 |
| `0x08000642` PMA TX copy | 3 |
| `0x08002704` EP4 receive/dispatch | 2 |
| `0x08001F20` command interpreter | 3 |
| `0x08002734` EP5 streaming receive | 2 |
| `0x08000B44` EP4 callback | 1 |
| `0x08000B24` EP2 callback | 1 |
| `0x08000B4E` EP5 callback | 1 |

The prior graph therefore did not merely include the low-level PMA copy
helpers; it also included the endpoint callbacks, the EP4 application parser,
and the EP5 stream accumulator identified by this trace.

## Evidence and reproducibility

- `artifacts/usb_pma_reference_trace.json` contains source identity, literal
  hits, Ghidra observations, shallow paths, and prior-graph membership.
- `artifacts/usb_pma_reference_trace.txt` is a compact review rendering.
- `analyze_usb_pma_reference.py` validates the canonical input, searches only
  the mapped lower 64 KiB, checks the expected hits, loads the earlier JSON
  artifact, verifies membership, and regenerates both artifacts.

The analyzed firmware SHA-256 is
`4a41014bcb542dfff5fc09bdfee01f5f61e72b8fbf3ef6ef872eda75de3f9bfb`,
matching the open Ghidra program and the prior experiment.

## Limitations and open questions

- The Ghidra observations are encoded as reviewable experiment evidence; the
  experiment script does not automate the Ghidra user interface.
- The occurrence at `0x0800EE98` could be reached through an unresolved
  computed data access, but it has no present Ghidra xrefs and is not assumed
  to be active PMA-related code.
- The endpoint 5 consumer remains an unresolved function-pointer call.
- A follow-up experiment could assign application semantics to the command
  values handled by `0x08001F20` and resolve its function table.
