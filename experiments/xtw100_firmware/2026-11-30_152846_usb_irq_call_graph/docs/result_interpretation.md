# Result interpretation

Status: completed draft

## Outcome

The vector target at `0x080006B6` is a USB low-priority interrupt dispatcher.
Its reachable instruction body occupies 246 bytes in two code ranges separated
by a literal pool. It directly invokes six fixed helpers for reset, suspend,
and wakeup events, and it uses a flash-resident table at `0x08003098` to invoke
endpoint callbacks indirectly.

The complete recovered graph contains 70 reachable entry points: the main
handler, 66 Ghidra-defined functions in the transitive direct-call closure,
and three two-byte callback stubs that are valid table targets but were not
independently defined as functions in Ghidra. Twenty-two deeper computed calls
remain unresolved and are retained explicitly in the JSON artifact.

## Fixed interrupt-event paths

| `USB_ISTR` condition | First call | Second call or effect |
| --- | --- | --- |
| `RESET` (`0x0400`) | `0x08000426`, inferred USB reset reinitialization | `0x08000B14`, which calls `0x080007CC` to reset software state |
| `SUSP` (`0x0800`) | `0x08000488`, sets suspend-related `USB_CNTR` bits | `0x08000B1C`, currently a no-op hook |
| `WKUP` (`0x1000`) | `0x080004A6`, clears the suspend bit in `USB_CNTR` | `0x08000B1E`, currently a no-op hook |
| `ESOF` (`0x0200`) | no call | acknowledges the status bit |
| `CTR` (`0x8000`) | no fixed direct call | dispatches through the endpoint callback table |

## Endpoint callback dispatch

The handler extracts the endpoint number from `USB_ISTR`, reads the
corresponding `USB_EPnR`, acknowledges the endpoint flag, and invokes the same
per-endpoint callback with one of three event codes:

- `1`: SETUP, when `CTR_RX` and `SETUP` are both set;
- `2`: OUT/RX, when `CTR_RX` is set without `SETUP`;
- `3`: IN/TX, when `CTR_TX` is set.

The table contains these targets:

| Endpoint | Callback target | Interpretation |
| --- | --- | --- |
| EP0 | `0x0800086A` | 618-byte control-endpoint state machine |
| EP1 | `0x08000B22` | two-byte no-op callback |
| EP2 | `0x08000B24` | event callback; delegates event codes 2 and 3 |
| EP3 | `0x08000B42` | two-byte no-op callback |
| EP4 | `0x08000B44` | callback that delegates unconditionally |
| EP5 | `0x08000B4E` | event callback; delegates event codes 2 and 3 |
| EP6 | `0x08000B6C` | two-byte no-op callback |
| EP7 | null | no callback installed |

## USB register evidence

The recovered transitive graph directly references:

- `USB_ISTR` at `0x40005C44`, read and acknowledged by the main handler and
  cleared during reset reinitialization;
- `USB_CNTR` at `0x40005C40`, written during reset and modified by the suspend
  and wakeup helpers;
- `USB_BTABLE` at `0x40005C50`, initialized by the reset helper;
- `USB_DADDR` at `0x40005C4C`, initialized during reset and later written by a
  reachable address-setting helper;
- `USB_EP0R` and the dynamic `USB_EPnR` family at
  `0x40005C00 + 4 * endpoint`, used for endpoint status, acknowledgement, and
  configuration.

The complete list preserves every recovered instruction site and access type.
No direct `USB_FNR` access was recovered in this graph. Packet-memory accesses
are not classified as peripheral registers.

## Function interfaces and sizes

Every recovered function record in `usb_irq_call_graph.json` includes its
entry, inclusive body limits, Ghidra body size, call depth, call edges, Ghidra
auto-signature, inferred interface when supported, and USB register accesses.
Interfaces for the handler, fixed USB helpers, software-reset helper, and
endpoint callbacks were inferred from exception semantics, call sites, and
decompiler data flow. Other interfaces remain marked `not_recovered`; the
generic Ghidra signature is retained without presenting it as a trustworthy C
prototype.

## Evidence and reproducibility

- `artifacts/usb_irq_call_graph.json` is the complete machine-readable result.
- `artifacts/usb_irq_call_graph.txt` is a compact review rendering.
- `artifacts/ghidra_call_graph_snapshot.json` preserves the Ghidra function
  metadata and call references used by the experiment.
- `analyze_usb_irq.py` validates the canonical firmware hash, resolves the
  endpoint table from the firmware itself, performs conservative Thumb
  constant propagation for register references, and regenerates both result
  artifacts.

The analyzed input is 131072 bytes with SHA-256
`4a41014bcb542dfff5fc09bdfee01f5f61e72b8fbf3ef6ef872eda75de3f9bfb`.

## Limitations

- Twenty-two register-indirect calls below the resolved endpoint callback
  layer are not assigned speculative targets.
- Ghidra had not defined the IRQ handler or three callback stubs as functions;
  their boundaries were reconstructed from reachable Thumb instructions and
  verified against their control flow.
- The constant-propagation pass is conservative. It can omit a peripheral
  access formed through arithmetic it does not model, but it does not infer a
  register solely from the interrupt-vector name.
- Semantic helper names are experiment interpretations; the firmware itself
  contains no symbols.

## Open questions

- Can the remaining computed calls be resolved from initialization tables or
  runtime object structures?
- Which EP2, EP4, and EP5 application-level roles correspond to the desktop
  client's programming protocol?
- Are all production firmware versions initialized with the same endpoint
  callback table?
