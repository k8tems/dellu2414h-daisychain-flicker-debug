# Pegasus chip debug accesses in KtdpIsp.exe

These names describe how the Kinetic AUX-ISP Tool v6.3.0 uses each address.
They are descriptive labels. No vendor register map was established, and
these host-side findings have yet to be verified against the registers
referenced by the Pegasus application in Ghidra. The observed startup
accesses below come from a separate firmware trace.
[Host tool analysis](../../../../../experiments/ktdpisp_exe/2026-12-11_233957_trace_aux_isp_packets/docs/result_interpretation.md)

The Kinetic console log from June 26, 2022 and `McdpISP.log` were
distributed with the tool. Their Intel adapter and Pegasus detection
lines describe the bundled log environment. The original Kinetic console
log is now preserved locally as `bin/ktdpIsp/KtdpISP_Console.bundled.log`.

## Dell U2414H device-information query

On 2026-12-12 at 00:18:18 local time, the user ran KtdpIsp.exe v6.3.0
with `-DevInfo`. The resulting `bin/ktdpIsp/KtdpISP_Console.log` has
SHA-256 `d882bc70073be2f0a9f12f4e14f2423c366061e95b2ea93ed78f2e2cde56691`.

| Field | Reported value |
| --- | --- |
| Selected graphics port | `NVidia: 0x80061082 [DP_External] - Pegasus App` |
| Chip | `Pegasus v2.0` |
| Current FW | `App v0.41 (Customer Rev: v8.0)` |
| New FW, parsed from the configured local image | `v0.60, Boot-code v1.1 (Customer Rev: v21.42)` |

The query confirms that the tool can obtain Pegasus device information
from this U2414H through the RTX 3060's DisplayPort path. The current
firmware field omits a boot-code version. The log records no ISP run,
full firmware readback, or AUX packet capture.

## Addresses used by the host tool

| Descriptive name | Address space and address | Observed use |
| --- | --- | --- |
| Branch ID and device information | Native DPCD `0x00503` | Read 6 bytes for discovery and 16 bytes for device information. The `PEGGG` prefix identifies Pegasus App, `PEGGBC` identifies its boot code, and `Dp4320` matches another Pegasus mode in the tool. |
| ISP mailbox descriptor pointer | Native DPCD `0x0040C` | After starting the temporary ISP driver, read a 3-byte pointer, then read a 12-byte descriptor at that DPCD address. The descriptor supplies the command and reply windows and their sizes. |
| First fallback identification register | GProbe `0xC802`, I²C destination `0x6E` | Read a 16-bit value and check its high byte for `0x28` or `0x26`. |
| Second fallback identification register | GProbe `0x8002`, I²C destination `0x60` | Read a 16-bit value. High byte `0x43` identifies Pegasus, and low byte `0x64` identifies DP2VGA in the tool's scan. |
| Pegasus chip revision register | GProbe `0x8004`, I²C destination `0x60` | Read and format the Pegasus chip revision in the device-information path. |
| Pegasus ISP setup address | GProbe target address `0x00009100`, I²C destination `0x60` | Write value `0x11` after entering ISP mode. The hardware function and bit meanings are unknown. |
| Pegasus firmware trailer | GProbe target memory `0x0043FFEC`, I²C destination `0x60` | Read 11 bytes with opcode `0x52`. The tool can try `0x0047FFEC` if the first read succeeds but the chip signature differs. |

The I²C destination values are separate from the GProbe register and
memory addresses. KtdpIsp.exe carries GProbe traffic over I²C-over-AUX
during discovery and device information. The 21.40 firmware image maps
file offset `0x3FFEC` to `0x0043FFEC` and contains
`01 01 00 00 50 45 47 47 BC FF FF` there. Those are bytes from the local
image. The device-information operation requests the corresponding bytes
from the connected chip and parses `New FW` from the local file.
[Pegasus image layout](sections.md)

## CPU addresses observed in Pegasus startup

| CPU address | Observed access |
| --- | --- |
| `0000:C9C0` | The application handoff stub writes the word `0x0400`. The boot-code handoff stub writes `0x043A`. |
| `0000:AA14` | Application startup sets bit 7 with a word read-modify-write. |
| `0000:BA14` | Application startup sets bit 7 with a word read-modify-write. |

The hardware names and effects of these startup accesses remain unknown.
[Pegasus startup trace](../../../../../experiments/pegasus_appwithboot/2026-12-11_124800_trace_splitter_app_ff00/docs/result_interpretation.md) · [Handoff stubs](sections.md#initialized-data-and-startup)

## Python-style pseudocode

The discovery sketch shows the Pegasus path and the fallback request
order. It omits other device families and Intel API retries.

```python
def probe_port(port):
    branch_id = native_aux_read(port, address=0x00503, count=6)
    if branch_id and branch_id.startswith((b"PEGGG", b"PEGGBC", b"Dp4320")):
        return "Pegasus", 0x60

    # Fallbacks apply when the native probe fails or the ID is unrecognized.
    first = gprobe_read_register(port, i2c_addr=0x6E, reg=0xC802)
    if first is not None:
        return classify_first_fallback(first), 0x6E

    second = gprobe_read_register(port, i2c_addr=0x60, reg=0x8002)
    if second is not None:
        if (second & 0xFF) == 0x64:
            return "DP2VGA", 0x60
        if second >> 8 == 0x43:
            return "Pegasus", 0x60
    return None


def read_pegasus_info(port, firmware_file):
    branch_info = native_aux_read(port, address=0x00503, count=16)
    chip_revision = gprobe_read_register(port, i2c_addr=0x60, reg=0x8004)
    trailer = gprobe_read_memory(port, i2c_addr=0x60,
                                 address=0x00400000 + 0x3FFEC, count=11)
    if trailer is not None and chip_signature(trailer) != "Pegasus":
        trailer = gprobe_read_memory(port, i2c_addr=0x60,
                                     address=0x0047FFEC, count=11)
    current_fw = decode_device_version(branch_info, trailer)
    new_fw = decode_image_version(firmware_file.read_bytes())
    return chip_revision, current_fw, new_fw


def read_isp_mailbox_descriptor(port):
    # The temporary ISP driver is already running at this point.
    pointer = native_aux_read(port, address=0x0040C, count=3)
    if pointer is None or len(pointer) != 3:
        return None
    descriptor_address = int.from_bytes(pointer, "little")
    if descriptor_address == 0:
        return None
    return native_aux_read(port, address=descriptor_address, count=12)
```

