"""Read NVIDIA link and power-state telemetry through the driver APIs."""

import ctypes as c
import os
from contextlib import contextmanager
from pathlib import Path

U32 = c.c_uint32
HANDLE = c.c_void_p
PU32 = c.POINTER(U32)
PORT_FIELDS = (
    "version", "dpcd_version", "max_link_rate", "max_lane_count", "link_rate",
    "lane_count", "color_format", "dynamic_range", "colorimetry", "bits_per_component_code",
    "capability_flags",
)


class PortInfo(c.Structure):
    _fields_ = [(name, U32) for name in PORT_FIELDS]


class DisplayId(c.Structure):
    _fields_ = [("version", U32), ("connector_type", c.c_int), ("id", U32), ("flags", U32)]


class ClockDomain(c.Structure):
    _fields_ = [("flags", U32), ("khz", U32)]


class Clocks(c.Structure):
    _fields_ = [("version", U32), ("clock_type", U32), ("domains", ClockDomain * 32)]


class Nvidia:
    def __init__(self):
        self.library = c.CDLL("nvapi64.dll" if c.sizeof(HANDLE) == 8 else "nvapi.dll")
        self.query = self.library.nvapi_QueryInterface
        self.query.argtypes = [U32]
        self.query.restype = HANDLE
        self.functions = {}
        self.nvml = None
        self.decoder_error = None
        status = self.call(0x0150E828)
        if status:
            raise RuntimeError(f"NvAPI_Initialize returned {status}")
        self.open_decoder()

    def call(self, code, types=(), *args):
        if code not in self.functions:
            address = self.query(code)
            if not address:
                return -3  # NVAPI_NO_IMPLEMENTATION
            self.functions[code] = c.CFUNCTYPE(c.c_int, *types)(address)
        return self.functions[code](*args)

    def open_decoder(self):
        candidates = [
            "nvml.dll",
            str(Path(os.environ.get("ProgramFiles", r"C:\Program Files")) /
                "NVIDIA Corporation" / "NVSMI" / "nvml.dll"),
        ]
        for candidate in candidates:
            try:
                library = c.CDLL(candidate)
                library.nvmlDeviceGetHandleByPciBusId_v2.argtypes = [
                    c.c_char_p, c.POINTER(HANDLE)
                ]
                library.nvmlDeviceGetDecoderUtilization.argtypes = [HANDLE, PU32, PU32]
                status = library.nvmlInit_v2()
                if status == 0:
                    self.nvml = library
                    return
                self.decoder_error = f"nvmlInit_v2 returned {status}"
            except (OSError, AttributeError) as error:
                self.decoder_error = str(error)

    def driver(self):
        version, branch = U32(), c.create_string_buffer(64)
        status = self.call(0x2926AAAD, (PU32, c.c_char_p), c.byref(version), branch)
        return {"status": status, "version": version.value, "branch": branch.value.decode("ascii", "replace")}

    def connected_displays(self, gpu):
        signature = (HANDLE, c.POINTER(DisplayId), PU32, U32)
        count = U32()
        status = self.call(0x0078DBA2, signature, gpu, None, c.byref(count), 0)
        if status or not count.value:
            return {"status": status, "displays": []}
        devices = (DisplayId * count.value)()
        devices[0].version = c.sizeof(DisplayId) | (3 << 16)
        status = self.call(0x0078DBA2, signature, gpu, devices, c.byref(count), 0)
        displays = []
        for device in devices[:count.value] if not status else ():
            port = PortInfo()
            port.version = c.sizeof(PortInfo) | (2 << 16)
            port_status = self.call(
                0xC64FF367, (HANDLE, U32, c.POINTER(PortInfo)),
                None, device.id, c.byref(port),
            )
            displays.append({
                "display_id": device.id,
                "mst_dynamic": bool(device.flags & 1),
                "mst_root": bool(device.flags & 2),
                "active": bool(device.flags & 4),
                "os_visible": bool(device.flags & 16),
                "connected": bool(device.flags & 64),
                "port_status": port_status,
                "port": {name: getattr(port, name) for name in PORT_FIELDS} if not port_status else None,
            })
        return {"status": status, "displays": displays}

    def snapshot(self):
        handles, count = (HANDLE * 64)(), U32()
        gpu_status = self.call(0xE5AC921F, (c.POINTER(HANDLE), PU32), handles, c.byref(count))
        gpus = []
        for index, gpu in enumerate(handles[:count.value]):
            pstate = U32()
            pstate_status = self.call(0x927DA4F6, (HANDLE, PU32), gpu, c.byref(pstate))
            clocks = Clocks()
            clocks.version = c.sizeof(Clocks) | (3 << 16)
            clock_status = self.call(0xDCB616C3, (HANDLE, c.POINTER(Clocks)), gpu, c.byref(clocks))
            gpus.append({
                "index": index,
                "pstate_status": pstate_status, "pstate": pstate.value if not pstate_status else None,
                "clock_status": clock_status,
                "clocks_khz": {
                    name: clocks.domains[slot].khz
                    for name, slot in (("graphics", 0), ("memory", 4), ("video", 8))
                    if not clock_status and clocks.domains[slot].flags & 1
                },
                "connected_displays": self.connected_displays(gpu),
                "decoder": self.decoder(gpu),
            })
        return {"gpus": gpus, "gpu_status": gpu_status}

    def decoder(self, gpu):
        if self.nvml is None:
            return {"error": self.decoder_error}
        bus, slot = U32(), U32()
        bus_status = self.call(0x1BE0B8E5, (HANDLE, PU32), gpu, c.byref(bus))
        slot_status = self.call(0x2A0A350F, (HANDLE, PU32), gpu, c.byref(slot))
        if bus_status or slot_status:
            return {"pci_status": [bus_status, slot_status]}
        # NVAPI PCI bus and slot are used to match the NVML device; avoid matching by enumeration order.
        device = HANDLE()
        address = f"{bus.value:02x}:{slot.value:02x}.0".encode("ascii")
        status = self.nvml.nvmlDeviceGetHandleByPciBusId_v2(address, c.byref(device))
        if status:
            return {"status": status, "pci_address": address.decode("ascii")}
        utilization, period = U32(), U32()
        status = self.nvml.nvmlDeviceGetDecoderUtilization(
            device, c.byref(utilization), c.byref(period)
        )
        return {"status": status, "percent": utilization.value, "sample_period_us": period.value}

    def close(self):
        if self.nvml is not None:
            self.nvml.nvmlShutdown()
        self.call(0xD22BDD7E)


@contextmanager
def sampler():
    instance = Nvidia()
    try:
        yield instance
    finally:
        instance.close()


def snapshot_with_driver():
    with sampler() as instance:
        data = instance.snapshot()
        data["driver"] = instance.driver()
        return data
