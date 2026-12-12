# Read Pegasus memory through NVIDIA AUX

## Objective

Reproduce the Kinetic tool's Pegasus reads on the DisplayPort-connected
Dell U2414H through the RTX 3060. Enumerate connected NVIDIA DisplayPort
outputs and use the first output whose branch ID matches `PEGGG` or
`Dp4320`.
Implement separate GProbe register and memory reads,
with memory requests restricted to `0x400000–0xFFFFFF` inclusive.

The user reported successful 16-byte reads at `0xFF0063` and
`0xFF7704` from the `Dp4320` branch on display `0x80061082`.
Multi-block readback remains unverified.

## Inputs and provenance

- [Prior KtdpIsp.exe trace](../../2026-12-11_233957_trace_aux_isp_packets/docs/result_interpretation.md)
  and its Ghidra snapshot provide the GProbe framing, opcodes, delays,
  packet lengths and Pegasus branch IDs. The traced executable
  is v6.3.0, SHA-256
  `58851a531d21ff77252e4c3157609d2c99ca296f38c8237abd05e5edc0f1de7f`.
- [User's device-information run](../../../../docs/AI/dell_u2414h/firmware/pegasus_appwithboot/chip_debug_app_ktdpisp.md#dell-u2414h-device-information-query)
  reported Pegasus v2.0, App v0.41, on NVIDIA display ID `0x80061082`.
  The RTX 3060 had driver 616.64. An earlier local 32-bit lookup confirmed
  the driver exposed the required AUX entry point. That lookup did not
  perform an AUX transfer.
- The display scan uses `NvAPI_EnumPhysicalGPUs` and
  `NvAPI_GPU_GetConnectedDisplayIds`.
  [NVIDIA GPU API reference](https://docs.nvidia.com/nvapi/group__gpu.html) ·
  [NVAPI interface IDs](https://github.com/NVIDIA/nvapi/blob/main/nvapi_interface.h)
- The 64-bit binding uses the recovered request layout documented in
  [gpu_aux's NVIDIA backend notes](https://github.com/cnbright/gpu_aux/blob/main/GPU_AUX_BACKEND_RESEARCH.md#nvidia-implementation).
  The NVIDIA function ID, transfer command values and field offsets agree
  with the relevant KtdpIsp.exe x86 functions. The script uses the
  reference's version field `0x00010028` and a `0x68`-byte buffer.
  KtdpIsp.exe uses version `0x00020068` and copies per-display fields.
  The version-1 request format remains to be verified on this RTX 3060.

Use 64-bit Python 3 on Windows and the installed NVIDIA display driver.
The script calls the system `nvapi64.dll` through the Python standard
library. It needs no copied helpers, additional package, or firmware
input file.

## Procedure and acceptance criteria

Run from this experiment directory after review.

```powershell
python read_pegasus.py probe
python read_pegasus.py register 0x8004
python read_pegasus.py memory 0x43FFEC 11
```

1. `probe` reads six bytes at native DPCD `0x00503` on each candidate
   until it finds `PEGGG` or `Dp4320`. KtdpIsp.exe assigns both IDs to
   the Pegasus device family at I²C address field `0x60`. The script
   prints the selected display ID
   and branch ID. The register and memory commands perform the same
   discovery on startup and print the selection to stderr.
2. `register` uses GProbe opcode `0x06` at I²C destination field
   `0x60`. The decoded 16-bit result at `0x8004` should agree with the
   v2.0 chip revision reported by the tool.
3. `memory` uses opcode `0x52` with the address and byte count encoded
   most-significant byte first, as in KtdpIsp.exe function `0x0044FAD0`.
   It checks the reply's framing, opcode and XOR. The block reader
   warns if a valid reply has a different data count. The range reader
   stops at that block and reports its address.
   For the trailer check, expect 11 data bytes and the four-byte `PEGG`
   marker at offsets 4–7. The installed Dell App v0.41 can contain
   different version bytes from the bundled image.
4. The whole memory span must be in `0x400000–0xFFFFFF`. Argument
   validation happens before the NVIDIA library is loaded. The planner
   splits the range at 64 KiB boundaries and caps each request at 100
   bytes as a precaution. The DDC framing limit is 122 data bytes per
   reply. The range reader joins complete blocks in address order.

The 16-byte `I2C_WRITE` for a memory read sends opcode `0x52`, the
address, and the count to endpoint `0x60`. The opcode requests a read.
Both memory and register reads wait 30 ms before reading the reply.
The NVIDIA transport reads the reply header and collects the rest
in AUX transfers of up to 16 bytes. Each transfer gets one retry after
300 ms if NVAPI reports AUX result `2`.

The script prints the probe result, register value, or memory bytes on
success. Save any experiment output you want to retain under
`artifacts/`. The reader does not collect a transfer trace.

## Resumable dump

```powershell
python read_pegasus.py dump 0xFF0000 0x10000 artifacts/pegasus_rom.sqlite3
python read_pegasus.py export artifacts/pegasus_rom.sqlite3
```

`db.py` handles SQLite storage. Each `dump` invocation appends its
range and block settings to the capture history and commits each
complete block. Use the same database for reads from the same monitor,
including shifted or overlapping ranges. The reader subtracts saved
coverage from the requested range before planning new requests. Failed
and short replies leave gaps for a later run. The first dump on an
older database preserves its original capture entry and saved bytes.

After the capture pass, the CLI exports a `.bin` and `.missing.json`
for that run's range alongside the database. The
latter lists any `0xFF`-filled ranges and the binary's SHA-256. An
incomplete export exits with status 1.

After an interruption, pass only the database path to `export`.
It uses the latest range in the capture history and the stored block
extents to rebuild both output files without opening NVAPI. A `dump`
whose requested range is already covered also skips NVAPI.

## Offline tests

From the experiment directory, run `python -m unittest test_read_pegasus`
after review. The tests patch `dp_aux.aux_transfer()`.
`connect_pegasus()` initializes NVAPI for live reads and returns the
display ID used by the GProbe functions.
The tests compare prepared register and memory packets against the prior
trace and check display selection, the branch probe, AUX receive sequence,
decoded data, short-reply warning, and checksum rejection using synthetic
replies. They also check the range planner, block order, and early stop
on an incomplete block. The capture test also checks gap export,
offline consolidation, and resuming only missing blocks.

