# Dell U2414H firmware interrupt handlers

This document contains the interrupt-handler analysis extracted from
[`firmware.md`](firmware.md). General execution and vector context remains in
the overview, and the event loop that consumes asynchronous state is described
in [`main_loop.md`](main_loop.md).

## Migration provenance

This document was migrated from
`xtw100_mojibake/docs/firmware/interrupts.md`. Technical claims were retained;
repository paths and device naming were adapted for this project.

Reference image:
`bin/dell_u2414h/firmware/a25l040a/original/A25L040A0-F.bin` (512 KiB),
SHA-256
`ab82e2c2141e88909d7596f48b28c089bbede84b6416301f8397e9f41ca89085`.

## Interrupt handlers

The image contains three confirmed interrupt-vector stubs in addition to the
reset vector:

| Vector | Conventional 8051 source | Handler | Confirming terminator |
| ---: | --- | ---: | ---: |
| `0x0003` | External interrupt 0 | `0x34E2` | `RETI` at `0x3520` |
| `0x000B` | Timer 0 | `0x27FE` | `RETI` at `0x29D7` |
| `0x0013` | External interrupt 1 | `0x29D8` | `RETI` at `0x2B97` |

Each handler saves CPU state on entry and restores it before `RETI`, confirming
that these targets are interrupt service routines rather than ordinary
functions. The source names in the table assume the standard early 8051
vector layout; the exact external hardware sources remain unidentified.

Bytes beginning at `0x0016` are a code-memory lookup table, not more vector
stubs. A `MOVC` at `0x30CD` reads this table using DPTR base `0x0016`. The table
overlaps the conventional vector locations at `0x001B` and above, so those
later standard interrupt sources must be absent, disabled, or differently
mapped on this 8051 derivative.

### External interrupt 0: `0x34E2`

- **Input:** External interrupt 0 plus status bit 5 at XDATA `0x2B10`, which
  indicates whether the associated hardware state needs to be reset.
- **Output:** Clears or reinitializes state at `0x4100`, `0x4104`, `0x4105`,
  and `0x3C25`, acknowledges through `0x2B08`, and clears CPU flag `IE0`.

This is a small event handler. It reads XDATA `0x2B10` bit 5 and, when set,
clears state at `0x4100` and `0x4105`, sets `0x4104` to 1, and clears the upper
two bits of `0x3C25`. It then acknowledges or clears state through `0x2B08`
and clears the `IE0` flag.

The behavior is consistent with a hardware state-change or reset event, but
there is not yet enough evidence to associate it with a display interface.

### Timer 0: `0x27FE`

- **Input:** Timer 0 overflow plus reload values at `0x48DE`/`0x48DF` and
  numerous software countdowns, mode flags, and pending periodic tasks.
- **Output:** Reloads `TH0`/`TL0`, advances or expires counters, schedules
  callbacks, updates periodic hardware state, and clears timer flag `TF0`.

This handler reloads `TH0` and `TL0`, advances or decrements many software
counters, sets periodic flags, and invokes scheduled callbacks. It is
primarily a system tick and deferred-work scheduler. It also updates hardware
state at addresses including `0x020C`, `0x0280`, and `0x02AA`.

The timer may support display timeouts, polling, or periodic processing, but
it does not appear to be the main DisplayPort interrupt handler. Its most
useful reverse-engineering outputs are the flags and callbacks that other
subsystems consume.

### External interrupt 1: `0x29D8`

- **Input:** External interrupt 1 plus multiplexed status at `0x2B29`/`0x2B2A`;
  receiver events and bytes are reported through the `0x3E00` and `0x1700`
  register blocks.
- **Output:** Dispatches event-specific helpers, copies received bytes into
  firmware buffers, acknowledges `0x3E` events through `0x3E1E`/`0x3E1F`,
  updates receiver state, and clears CPU flag `IE1`.

This is the strongest current candidate for an interrupt associated with an
external display or input interface. It multiplexes several hardware events
using status registers `0x2B29` and `0x2B2A` and dispatches multiple helper
routines.

One major branch services the XDATA `0x3E00` register block:

- status registers at `0x3E12` and `0x3E13`;
- incoming values at `0x3E04` and `0x3E06`;
- interrupt acknowledgement at `0x3E1E` and `0x3E1F`;
- collection of as many as approximately 50 received bytes into a buffer;
- separate handling for multiple status/event types.

The handler also dispatches a large helper that processes interrupt flags at
`0x1756` and `0x1757` and maintains state in the `0x1800`-`0x18E0` range.
Together these operations resemble a receiver or communications-peripheral
state machine. They do not yet prove that the peripheral is DisplayPort; the
next decisive step is to identify the hardware blocks at `0x3E00` and
`0x1700` and trace the consumers of their received data.
