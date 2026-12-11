# KtdpIsp.exe console and AUX packet trace

## What the logged run did

The v6.3.0 console log reaches the `-DevInfo` / `-ChipInfo` branch. Both
options print `[Device Information]` and call `0x00433b90`. The separate
`-Run` branch prints `[Execute ISP]` and calls `0x00433e00`. The log
records detection and version reporting. Its `New FW` field comes from
parsing the host-side image, so it provides no evidence of a flash write.

The entry at `0x00437f40` initializes logging, prints the tool banner and
file paths, and scans for a graphics adapter before dispatching to either
branch. The user-named function appears as `kinetic_aux_isp_tool_consol`
in the active Ghidra database.

## Intel discovery and device information

The Intel backend creates the COM object `Igfxext.CUIExternal`
(`0x0043c360`). Its vtable at `0x005fc4d8` maps the DDC read and write
wrappers to `0x0043b340` and `0x0043b0d0`, and the native AUX read and
write wrappers to `0x0043bad0` and `0x0043b860`. External flat panels use
the 32-byte Intel request through `0x0043aed0`. LS-PCON IDs `0x000c`
through `0x000f` use the separate 160-byte request through `0x0043afe0`.
The Intel operation field is `9` for native reads and `8` for native
writes. DDC writes use operation `0`, or `4` while further chunks remain.
DDC reads start with operation `5` for a two-byte header, then read the
remaining bytes in chunks of at most 16 using operation `5` until the last
chunk, which uses `1`. A zero second header byte produces `Read nothing`.
These are Intel API fields, and the byte strings below are I²C write data
passed through that API. The experiment had no AUX wire capture.

1. **Scan.** For each enumerated port, `0x004434b0` first reads six bytes
   at native DPCD `0x00503`. The branch table accepts the five-byte prefix
   `PEGGG` as Pegasus App, `PEGGBC` as Pegasus boot code, and `Dp4320`
   as a third Pegasus mode. All three select DDC address field `0x60`.
   `Dp1.4` does not match the table. If the DPCD probe fails or the ID
   does not match, `0x004436d0` tries a GProbe two-byte register read at
   `0x6e:c802`. If that fails it tries `0x60:8002`. The latter recognizes
   Pegasus when the high byte of the decoded value is `0x43`, and DP2VGA
   when the low byte is `0x64`. The tables are at `0x005be8f8` and
   `0x005beaa0`.
2. **Match to the log.** The `0x0100` line reports a successful native
   read that returned `Dp1.4`, followed by the failed GProbe fallback.
   `0x0200` matches by native DPCD and is selected. Its logged
   `Pegasus App` classification is consistent with `PEGGG`. The
   LS-PCON lines report empty branch IDs and unsuccessful fallback.
   The excerpt does not enumerate individual writes or retries.
3. **Read the selected device.** The information path
   `0x00433b90 → 0x004337b0 → 0x00441020` reads 16 bytes from
   `0x00503` in `0x004458c0`. For Pegasus, the device-info routine
   `0x00446bc0` reads GProbe register `0x8004` at address field `0x60`
   for chip revision, parses version bytes from the DPCD block, and calls
   `0x004474b0` to read an 11-byte firmware trailer at target memory
   `0x43ffec`. It can also read `0x47ffec` when the first trailer has
   a different chip signature. These target memory addresses travel
   inside GProbe commands, while `0x00503` is a native DPCD address.
   `0x00433a50` loads and parses the local image for `New FW`.

### Reconstructed DDC write buffers

The encoder at `0x00450640` copies the GProbe bytes except their inner
checksum into `51 LL c2 00 00 … XX`. For inner length byte `N`, the
outer length byte is `0x80 | (N + 2)`. The outer checksum `XX` is the
XOR of the destination address field, `0x51`, `0xc2`, `LL`, and
the copied GProbe bytes. The reply parser at `0x0044f0c0` checks the
address, `c2 00 00` prefix and XOR seeded with `address ^ 0x92 ^ LL`.
`0x004501c0` waits 10 ms after a successful register request and looks
for opcode `06` in the decoded reply. `0x00445780` retries its reply
read up to five times. The address column is the address field supplied
to Intel, separate from the data bytes.

| Use | Intel address field | Complete write buffer in hex |
| --- | --- | --- |
| First fallback, register `0xc802` | `6e` | `51 87 c2 00 00 05 06 c8 02 b3` |
| Second fallback, register `0x8002` | `60` | `51 87 c2 00 00 05 06 80 02 f5` |
| Pegasus chip revision, register `0x8004` | `60` | `51 87 c2 00 00 05 06 80 04 f3` |
| Pegasus trailer, read 11 bytes at `0x43ffec` | `60` | `51 8d c2 00 00 0b 52 00 43 ff ec 00 00 00 0b 7c` |

The older MegaChips v5.1 log corroborates the distinction between the
external ports `0x0100` and `0x0200` and the use of address field
`0x60` in that tool. Its first scan found no available port and its
second reported `0x0200` as OK. It records neither v6.3.0's native
branch-ID decision nor packet byte contents.

## What `-Run` can send

The console loads the configured ISP driver and firmware image and
starts the worker at `0x00433de0`. Its three calls are pre-hook
`0x004404c0`, programming dispatcher `0x00441260`, and post-hook
`0x004404d0`. The dispatcher reidentifies the target, checks the image
and device types, then calls the selected control object's programming
method. For Pegasus, selector `0x00442040` chooses the
`mcdp_gp_aux_isp_control` object. Its vtable at `0x005bfbd8` gives
`0x00448880` as the programming method.

The table uses hex GProbe bytes **before** the transport appends the
checksum. Multi-byte address and length fields shown in commands are
big-endian.

| Stage | Transport and request |
| --- | --- |
| Enable debug and enter ISP | DDC at `0x60`. DebugOn is `03 09`. Enter ISP uses `04 20 00`. The Pegasus path follows it with `0b 51 00 00 91 00 00 00 00 11`, a write to target address `0x9100` with value `0x11`. See `0x00448250`, `0x00448410`, and `0x00450380`. |
| Load and start the temporary driver | DDC. Opcode `13` carries a 16-bit target address and up to `0x75` image bytes per command. The Pegasus load starts at `0x1800`. Opcode `1d` starts the driver at that address. See `0x00448440`, `0x0044fe50`, `0x00445fb0`, and `0x0044fda0`. |
| Discover native mailbox | The mode flag changes from 1 to 2 at `0x004489a6`. A native AUX read fetches three bytes from DPCD `0x0040c`, then reads a 12-byte descriptor at the address indicated by those bytes. It supplies write and reply windows, sizes, and the two payload length-register addresses. See `0x004451c0`. |
| Read flash ID | Native mailbox GProbe command `09 1c ff 00 00 20 00 00`. `0x0044f970` polls for inner reply `05 1c ID_hi ID_lo …` and requires a nonzero ID. |
| Erase | Native mailbox command `05 19 hi lo`, where the last two data bytes select the erase operation. The common default is `ff ff`. Conditional branches use other selectors, including `ff b1` for the 256 KiB case when the relevant boot-code conditions apply. See `0x00447a40` and `0x0044f810`. |
| Write image regions | Native mailbox command `03 10` primes each fast write. The next header transfers a four-byte target address and four-byte data count. `0x00446000` splits the image by negotiated window capacity, capped at `0x1fc` data bytes per chunk, skips all-`ff` chunks, and appends a four-byte big-endian field containing a 16-bit CRC. The polynomial and initial remainder are both `0x1021`. The writer sends the second mailbox window first, then the first, posting each byte count after writing that half. It polls the reply window and clears it. Dispatch at `0x00447d80` writes boot code, application code, optional CMDB, and the firmware signature when present. |
| Exit ISP | `04 20 01` over the current transport. The common cleanup path attempts it even after an earlier stage fails, then restores the DDC mode flag. |

In mode 2, ordinary commands append an XOR of the preceding inner bytes.
`0x00445aa0` writes the command body and checksum at mailbox base plus
one before writing the length byte at base to submit the command.
`0x00445b20` uses a separate length register for the fast-write header.
`0x00444c80` handles the two firmware payload windows. The mailbox
addresses are runtime values. The bundled `isptemp_spi.bin` is 8,192
bytes with SHA-256
`881faaccd57e802fcb079ba542a81a457a57f8fa5ccf370a746b89092be7b97c`.
The local 21.40 firmware image is 262,144 bytes with SHA-256
`15f27571fa01fd96b778f41127d6fb1f948607cc7ad56d7ca890808bda2e04a`.
Neither file's bytes were sent in this experiment.

## Evidence and remaining limits

The [Ghidra snapshot](../artifacts/ghidra_trace.json) records function
decompilations by entry address, branch tables, vtables, xrefs and
selected disassembly. Ghidra had no function definition for the worker
entry, so the worker calls were resolved from its relative CALL bytes.
Several x86 functions also have incomplete decompiler signatures. The
erase command, window selection, encoder, and programming dispatch
constants were checked against the instruction listing.

This identifies PC-to-GPU driver transfers and their requested AUX
operations. The hardware's actual reply bytes, runtime window addresses,
and GPU-generated AUX headers, segmentation and retries still require
a trace. The logs do not establish whether Dell's U2414H accepts the
same commands or exposes the same ISP mailbox.

