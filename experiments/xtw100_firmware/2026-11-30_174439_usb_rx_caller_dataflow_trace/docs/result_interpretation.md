# Result interpretation

Status: completed draft

## Scope note

The backtrace portion of this experiment was partly redundant: the earlier USB
IRQ call-graph experiment had already established the endpoint 4 and endpoint
5 callback paths and their immediate receive functions. Its useful new result
comes primarily from the forward data-flow trace, which follows each copied
SRAM buffer to the application parser, stream consumer boundary, or endpoint 0
control-transfer logic. The repeated backtrace serves mainly as a consistency
check against the earlier graph.

## Outcome

Ghidra reports six direct call references to `usb_copy_rx_pma_to_sram` at
`0x080005EC`, distributed across five distinct caller functions. The duplicate
occurs in the endpoint 5 stream receiver, which has separate first-packet and
continuation-packet branches.

The callers do not represent five independent XTW100 command parsers. They
separate into three functional groups:

1. endpoint 0 standard USB control-transfer handling;
2. endpoint 4 XTW100 application-command handling; and
3. endpoint 5 streaming-data accumulation, also referenced by the endpoint 2
   callback-table entry.

The XTW100 application parser is `0x08001F20`. The endpoint 4 receive function
passes the copied SRAM command buffer directly to it, and it dispatches on
byte 1—the opcode position documented from the desktop client.

## Direct caller inventory

| Caller | Size | Copy call site(s) | Endpoint argument | SRAM destination | First meaningful consumer |
| --- | ---: | --- | ---: | --- | --- |
| `0x08002734` | 144 bytes | `0x08002742`, `0x08002786` | `0x05` | `DAT_080027DC`, optionally plus accumulated length | Unresolved function pointer at `*(DAT_080027C8 + 0x14)` |
| `0x08002704` | 48 bytes | `0x0800270C` | `0x04` | `DAT_080027D8` | Application parser `0x08001F20` |
| `0x080007EE` | 12 bytes | `0x080007F4` | `0x00` | `DAT_08000B00` | Endpoint 0 setup parser/state machine `0x0800086A` |
| `0x0800082E` | 34 bytes | `0x08000836` | `0x00` | Current control-data pointer stored through `DAT_08000B04` | Request-specific buffer configured during setup handling |
| `0x0800085E` | 12 bytes | `0x08000864` | `0x00` | `DAT_08000B08` | Likely endpoint 0 status-stage sink; no further parse recovered |

All five caller interfaces are recovered as `void function(void)`. They are
invoked by endpoint callbacks and obtain their endpoint-specific state through
globals rather than function parameters.

## One-level backtrace

| Receive caller | Immediate parent(s) | Parent size | Recovered parent interface |
| --- | --- | ---: | --- |
| `0x08002734` | `0x08000B24`, `0x08000B4E` | 30 bytes each | `void callback(int event_code)` |
| `0x08002704` | `0x08000B44` | 10 bytes | `void callback(int event_code)`; argument ignored |
| `0x080007EE` | `0x0800086A` | 618 bytes | `void endpoint0_callback(int event_code)` |
| `0x0800082E` | `0x0800086A` | 618 bytes | `void endpoint0_callback(int event_code)` |
| `0x0800085E` | `0x0800086A` | 618 bytes | `void endpoint0_callback(int event_code)` |

The Ghidra direct-caller lists for the endpoint callbacks are empty because
`USB_LP_CAN_RX0_IRQHandler` reaches them indirectly through the flash-resident
endpoint callback table. The earlier IRQ experiment resolves that table and
supplies the missing incoming edges.

## Endpoint 4: application-command parser

The endpoint 4 path is:

```text
USB_LP_CAN_RX0_IRQHandler (0x080006B6)
  -> endpoint callback 0x08000B44
  -> receive/dispatch 0x08002704
  -> usb_copy_rx_pma_to_sram(0x04, DAT_080027D8)
  -> parser 0x08001F20(DAT_080027D8, DAT_080027D0)
```

`0x08001F20` is 356 bytes and switches on `command[1]`. Its observed cases are
`1`, `2`, `3`, `4`, `5`, `7`, `8`, `9`, `10`, `11`, and `12`. This matches the
desktop-client protocol layout, where byte 0 is a class or flag and byte 1 is
the command opcode. In particular, a payload beginning `00 09` reaches switch
case `9`, strongly corroborating that this is the parser used for automatic
chip detection.

After parsing, `0x08002704` tests `command[0]`. When it is zero, the function
queues a 64-byte response from `DAT_080027D0` through endpoint address `0x85`
using `usb_copy_tx_sram_to_pma`. This also agrees with the host-visible
request/response behavior documented for commands such as `00 09`.

## Endpoint 5: streaming-data consumer boundary

The endpoint 5 receive path is:

```text
USB_LP_CAN_RX0_IRQHandler (0x080006B6)
  -> endpoint callback 0x08000B4E on event 2
  -> stream receiver 0x08002734
  -> usb_copy_rx_pma_to_sram(0x05, accumulation buffer)
  -> configured function pointer at *(DAT_080027C8 + 0x14)
```

For configured transfer sizes up to 64 bytes, the receiver can invoke the
consumer in chunks. For larger transfers it appends packets until the expected
length is present, then invokes the same consumer. This function is transport
and accumulation logic, not an opcode parser.

The endpoint 2 callback at `0x08000B24` contains the same event dispatch as
the endpoint 5 callback and also calls `0x08002734`. The stream receiver itself
explicitly requests endpoint `0x05`, so the endpoint 2 table entry may be
unused, shared infrastructure, or an alias for a configuration not exercised
by the desktop client. This experiment does not assign it an unsupported
host-visible purpose.

## Endpoint 0: standard USB control parser

The three small endpoint 0 callers are stages of one 618-byte control-transfer
state machine at `0x0800086A`, not separate application-command parsers.

- `0x080007EE` copies the SETUP payload into `DAT_08000B00`. The parent then
  reads the standard USB setup fields, including request type, request,
  value/index fields, and length.
- `0x0800082E` receives an OUT data stage into a pointer selected during SETUP
  processing, advances that pointer, and reduces the remaining byte count.
- `0x0800085E` copies an endpoint 0 receive event into a fixed auxiliary
  buffer. Its position in the state machine is consistent with a status-stage
  sink, but that exact role remains medium-confidence.

## Corroboration with the prior IRQ graph

Every function recorded by this experiment already appears in
`2026-11-30_152846_usb_irq_call_graph`:

| Graph depth | Functions in this experiment |
| ---: | --- |
| 1 | Endpoint callbacks `0x0800086A`, `0x08000B24`, `0x08000B44`, `0x08000B4E` |
| 2 | Five direct callers of `usb_copy_rx_pma_to_sram` |
| 3 | `usb_copy_rx_pma_to_sram` and application parser `0x08001F20` |

The prior graph therefore contained the complete high-level receive routing.
This experiment adds the missing interpretation of destination buffers and
identifies which reachable function is the application parser.

## Evidence and reproducibility

- `artifacts/usb_rx_caller_dataflow_trace.json` preserves the call sites,
  function interfaces and sizes, parent relationships, receive paths,
  destination-buffer consumers, and prior-graph membership.
- `artifacts/usb_rx_caller_dataflow_trace.txt` is a compact rendering.
- `analyze_usb_rx_callers.py` validates the canonical firmware, verifies every
  recorded function against the previous graph, checks the relevant endpoint
  callback-table targets, and regenerates both artifacts.

The canonical firmware SHA-256 is
`4a41014bcb542dfff5fc09bdfee01f5f61e72b8fbf3ef6ef872eda75de3f9bfb`.

## Limitations and next questions

- The endpoint 5 configured consumer remains unresolved.
- The exact role of endpoint 2 in the callback table is not established by
  host traffic.
- The endpoint 0 helper at `0x0800085E` has only a medium-confidence
  status-stage interpretation.
- A focused follow-up can analyze `0x08001F20` case by case and map its switch
  cases to the desktop-client opcodes.
