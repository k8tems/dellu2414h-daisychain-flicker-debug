# Result interpretation

Status: completed draft

## Outcome

Opcode 9 does not use one generic probe peripheral. Its two branches use
different mechanisms:

1. the first branch uses the STM32F103's hardware SPI1 peripheral in
   full-duplex master mode, with PA4 driven as an active-low chip select; and
2. the fallback branch implements a two-wire/I2C-like protocol directly in
   software by changing and sampling GPIOA PA5 and PA7.

The first branch really does send command byte `0x9F` to the attached target
while chip select is low. SPI1 shifts three additional byte times to receive
the three identification bytes. The returned bytes are staged in a stack-local
receive area and then copied into the opcode response buffer.

The fallback capacity check is logically restorative but not strictly
read-only: it temporarily writes a distinguishing byte to target memory,
rereads two addresses to test aliasing, and restores the original byte before
returning. An interruption or communication failure between the write and
restore could therefore leave target data changed.

## First probe: hardware SPI1

### Initialization

The first probe initializer at `0x08003156` configures GPIO control lines and
calls the generic SPI initializer at `0x08000B70` with SPI1 base address
`0x40013000` and request byte `0x10` as the speed selection.

For SPI1, the initializer:

- enables the GPIOA and SPI1 clocks through `RCC_APB2ENR`;
- toggles SPI1 reset through `RCC_APB2RSTR`;
- configures GPIOA pins 5-7 through `GPIOA_CRL`;
- sets `SPI1_CR1.MSTR` for master mode;
- sets `SPI1_CR1.SSM` and `SSI` for software NSS management;
- sets both `CPOL` and `CPHA`, selecting SPI mode 3;
- maps speed values 0-7 to the `BR[2:0]` baud-rate divider field; and
- sets `SPI1_CR1.SPE` to enable the peripheral.

The default STM32F103 SPI1 pin mapping is PA5 SCK, PA6 MISO, and PA7 MOSI.
PA4 is controlled separately through `GPIOA_BSRR` and `GPIOA_BRR` and brackets
each command as an active-low chip-select signal.

The GPIO initializer writes configuration nibble `0xB` for PA5-PA7, which RM0008
defines as 50 MHz alternate-function push-pull. Applying that mode to PA6 is
unusual for an SPI master MISO signal and should be checked against the board
wiring or live register state before treating the pin configuration as an
ideal reference design. The SPI register and transfer behavior nevertheless
clearly implement full-duplex byte exchange.

Other GPIO writes set PA2-PA4 high and clear PB2. Their exact socket-control,
power, or routing roles cannot be determined from firmware alone.

### Byte exchange

The byte primitive at `0x08000D08` operates directly on SPI registers:

```text
wait until SPI1_SR.TXE == 1
write transmit byte to SPI1_DR
wait until SPI1_SR.RXNE == 1
read received byte from SPI1_DR
```

The array helper at `0x0800312C` repeats this operation for every byte, storing
each simultaneously received byte into a caller-provided receive array. The
SPI peripheral produces the clock and serial waveforms; the firmware does not
toggle SCK or MOSI once SPI1 is configured.

### Status transaction

The status helper at `0x080031CC` performs this transaction:

```text
PA4 low
exchange 2 bytes: 05 <dummy>
PA4 high
return received_byte[1] & 1
```

The opcode-9 wrapper repeats the transaction until bit 0 clears. This is
consistent with polling the common serial-flash busy/WIP bit using status
command `0x05`.

### Identification transaction

The identification helper at `0x080031FC` performs:

```text
PA4 low
exchange 4 bytes: 9f <dummy> <dummy> <dummy>
PA4 high
copy received_byte[1:4] to response[0:3]
```

Only the first transmit byte is deliberately initialized. The other three
transmit positions contain non-semantic stack bytes and serve only to generate
three further SPI byte times. This works because the serial-flash ID command
ignores MOSI data after `0x9F` while returning its ID on MISO.

The four simultaneously received bytes are stored in a stack-local array. The
byte received while transmitting `0x9F` is discarded; the following three are
copied into the response buffer. The wrapper rejects `00 00 00` and
`ff ff ff`; otherwise it writes response type 1 at offset 4.

## Fallback: software two-wire signaling

### No STM32 I2C peripheral

No I2C peripheral register access occurs in the recovered fallback path.
Instead, firmware directly uses:

- PA5 as the clock line, mask `0x20`;
- PA7 as the bidirectional data line, mask `0x80`;
- `GPIOA_BSRR` to drive a line high;
- `GPIOA_BRR` to drive a line low;
- `GPIOA_IDR` bit 7 to sample the data line; and
- the PA7 nibble in `GPIOA_CRL` to change between output and input modes.

The firmware uses PA7 configuration nibble `0x3` while transmitting and
`0x8` while receiving or checking acknowledgement. These correspond to 50 MHz
general-purpose push-pull output and input with pull-up/pull-down respectively.
Because the transmit state is push-pull rather than open-drain, this document
describes the bus as I2C-like rather than claiming standards-compliant I2C.

### Start and stop conditions

The start helper at `0x08003DA8` performs:

```text
PA5 high
PA7 high
PA7 low while PA5 remains high
PA5 low
```

The stop helper at `0x08003DCE` performs:

```text
PA7 low
PA5 high
PA7 high while PA5 remains high
```

These are the conventional logical shapes of two-wire START and STOP
conditions.

### Transmit, receive, and acknowledgement

The transmit helper at `0x08003F5A` places PA7 in output mode and sends one
byte most-significant bit first. For each bit it drives PA7, raises PA5, and
lowers PA5. After eight bits it changes PA7 to input mode, enables the pull-up,
raises PA5, and polls PA7 for a low acknowledgement.

The receive helper at `0x08003EB8` places PA7 in input mode and then, for each
of eight bits, raises PA5, samples `GPIOA_IDR` bit 7, and lowers PA5. It restores
PA7 to output mode before returning the assembled byte.

Device and memory addressing is assembled by `0x08003FA2`. Depending on the
selected address width, it sends an `0xA0`/`0xA1`-family device byte followed
by one or two address bytes. The probe wrapper also tries `0xA2` and `0xA3` to
distinguish addressing behavior.

## Capacity alias test

The helper at `0x080040B2` checks candidate offsets `0x2000`, `0x8000`, and
`0x10000`. For each candidate it:

1. reads and saves the byte at address zero;
2. reads and saves the byte at the candidate address;
3. chooses a test byte different from both saved values;
4. writes the test byte to the candidate address;
5. rereads address zero and the candidate address;
6. concludes that the addresses alias when both reflect the test byte; and
7. restores the original value at the aliased physical location or at the
   candidate address before returning.

Returning the first aliased offset gives the inferred capacity. If none of
the candidates aliases, the wrapper uses its final fallback value. This
explains how the firmware can detect capacity without a JEDEC-style ID.

Although normal control flow restores the changed byte, this operation writes
the target. Power loss, reset, or a bus error after the test write but before
restoration could corrupt one byte. Opcode 9 should therefore not be described
as unconditionally non-destructive for fallback serial memories.

## Buffers and result propagation

There is no single dedicated hardware "probe buffer." Several storage regions
have different roles:

| Storage | Address/location | Role |
| --- | --- | --- |
| USB command buffer | `0x20000B04` | Receives the 64-byte endpoint-4 request from USB PMA |
| Shared descriptor state | `0x200005D8` | Receives the first 32 request bytes for command-family state |
| Function table | `0x200005B0` | Holds the selected probe-family operations |
| USB response buffer | `0x200005F8` | Receives ID/capacity and result type, then supplies endpoint `0x85` |
| SPI TX/RX staging | Current stack frame | Holds the two- or four-byte full-duplex transaction arrays |
| Fallback byte staging | Registers and locals | Holds read bytes, test value, and restored values during alias testing |

The complete first-probe data path is:

```text
request in USB PMA
  -> SRAM command buffer 0x20000B04
  -> recv_opcode_dispatcher
  -> stack TX array containing 0x9F plus three dummy bytes
  -> SPI1_DR and physical SPI pins
  -> stack RX array
  -> response bytes 0..2 at 0x200005F8
  -> 64-byte copy to endpoint 0x85 PMA
  -> USB IN response to the desktop client
```

## Register map used by the probe paths

| Address | RM0008 register | Observed use |
| ---: | --- | --- |
| `0x4002100C` | `RCC_APB2RSTR` | Reset SPI1 |
| `0x40021018` | `RCC_APB2ENR` | Enable GPIOA and SPI1 clocks |
| `0x40010800` | `GPIOA_CRL` | Configure PA2-PA7 and switch PA7 direction |
| `0x40010808` | `GPIOA_IDR` | Sample fallback data/ACK on PA7 |
| `0x40010810` | `GPIOA_BSRR` | Set PA4/PA5/PA7 high |
| `0x40010814` | `GPIOA_BRR` | Drive PA4/PA5/PA7 low |
| `0x40010C10` | `GPIOB_BSRR` | Set auxiliary GPIOB control lines |
| `0x40010C14` | `GPIOB_BRR` | Clear auxiliary GPIOB control lines |
| `0x40013000` | `SPI1_CR1` | Configure and enable SPI1 |
| `0x40013008` | `SPI1_SR` | Poll `TXE` and `RXNE` |
| `0x4001300C` | `SPI1_DR` | Exchange each SPI byte |

## Evidence and reproducibility

- `analyze_probe_mechanism.py` validates the canonical image, the previous
  opcode-9 result, and every encoded peripheral-address literal used by the
  report.
- `artifacts/probe_mechanism_ghidra_snapshot.json` preserves function metadata,
  validated literals, and key instruction sites.
- `artifacts/opcode_9_probe_mechanism.json` is the structured analysis.
- `artifacts/opcode_9_probe_mechanism.txt` is the compact review summary.

The canonical input is 131072 bytes with SHA-256
`4a41014bcb542dfff5fc09bdfee01f5f61e72b8fbf3ef6ef872eda75de3f9bfb`.

## Limitations and open questions

- Firmware establishes MCU pin behavior but cannot establish how those pins
  route through the programmer socket, level shifters, multiplexers, or target
  adapters.
- The PA6 alternate-function output configuration is unusual for SPI1 MISO
  and needs hardware correlation or a live register capture.
- Auxiliary PA2, PA3, PB1, and PB2 control-line purposes remain unresolved.
- The exact timing produced by the delay helper depends on the configured CPU
  clock and has not been measured.
- Static analysis cannot prove electrical signal integrity or target-device
  behavior.
- No hardware transaction was performed in this experiment.
