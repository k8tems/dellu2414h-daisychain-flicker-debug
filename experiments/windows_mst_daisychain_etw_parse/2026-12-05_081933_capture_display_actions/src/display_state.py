"""Read active Windows display paths through the DisplayConfig API."""

import ctypes as c

U32 = c.c_uint32
I32 = c.c_int32
ACTIVE_PATHS = 2
INSUFFICIENT_BUFFER = 122


class Luid(c.Structure):
    _fields_ = [("low", U32), ("high", I32)]


class Pair(c.Structure):
    _fields_ = [("first", U32), ("second", U32)]


class Source(c.Structure):
    _fields_ = [("adapter", Luid), ("id", U32), ("mode_index", U32), ("status", U32)]


class Target(c.Structure):
    _fields_ = [
        ("adapter", Luid), ("id", U32), ("mode_index", U32), ("technology", I32),
        ("rotation", I32), ("scaling", I32), ("refresh", Pair), ("scan_order", I32),
        ("available", I32), ("status", U32),
    ]


class PathInfo(c.Structure):
    _fields_ = [("source", Source), ("target", Target), ("flags", U32)]


class Signal(c.Structure):
    _fields_ = [
        ("pixel_rate", c.c_uint64), ("hsync", Pair), ("vsync", Pair),
        ("active", Pair), ("total", Pair), ("standard", U32), ("scan_order", I32),
    ]


class SourceMode(c.Structure):
    _fields_ = [
        ("width", U32), ("height", U32), ("pixel_format", I32),
        ("x", I32), ("y", I32),
    ]


class ModeData(c.Union):
    _fields_ = [("signal", Signal), ("source", SourceMode)]


class ModeInfo(c.Structure):
    _fields_ = [("kind", I32), ("id", U32), ("adapter", Luid), ("data", ModeData)]


class DeviceHeader(c.Structure):
    _fields_ = [("type", I32), ("size", U32), ("adapter", Luid), ("id", U32)]


class TargetName(c.Structure):
    _fields_ = [
        ("header", DeviceHeader), ("flags", U32), ("technology", I32),
        ("manufacturer", c.c_uint16), ("product", c.c_uint16), ("connector", U32),
        ("friendly_name", c.c_wchar * 64), ("device_path", c.c_wchar * 128),
    ]


def snapshot():
    user32 = c.windll.user32
    paths_count, modes_count = U32(), U32()
    for _ in range(4):
        status = user32.GetDisplayConfigBufferSizes(
            ACTIVE_PATHS, c.byref(paths_count), c.byref(modes_count)
        )
        if status:
            raise c.WinError(status)
        paths = (PathInfo * max(1, paths_count.value))()
        modes = (ModeInfo * max(1, modes_count.value))()
        status = user32.QueryDisplayConfig(
            ACTIVE_PATHS, c.byref(paths_count), paths, c.byref(modes_count), modes, None
        )
        if status != INSUFFICIENT_BUFFER:
            break
    if status:
        raise c.WinError(status)

    results = []
    for path in paths[:paths_count.value]:
        source, target = path.source, path.target
        name = TargetName()
        name.header = DeviceHeader(2, c.sizeof(TargetName), target.adapter, target.id)
        name_status = user32.DisplayConfigGetDeviceInfo(c.byref(name))
        entry = {
            "source_adapter": [source.adapter.high, source.adapter.low],
            "source_id": source.id,
            "target_adapter": [target.adapter.high, target.adapter.low],
            "target_id": target.id,
            "target_name_status": name_status,
            "monitor_name": name.friendly_name or None,
            "monitor_path": name.device_path or None,
            "available": bool(target.available),
            "technology": target.technology,
            "refresh_hz": [target.refresh.first, target.refresh.second],
            "path_flags": path.flags,
        }
        if source.mode_index < modes_count.value and modes[source.mode_index].kind == 1:
            mode = modes[source.mode_index].data.source
            entry["desktop"] = [mode.width, mode.height, mode.x, mode.y]
        if target.mode_index < modes_count.value and modes[target.mode_index].kind == 2:
            signal = modes[target.mode_index].data.signal
            entry["signal"] = {
                "active": [signal.active.first, signal.active.second],
                "total": [signal.total.first, signal.total.second],
                "pixel_rate_hz": signal.pixel_rate,
                "refresh_hz": [signal.vsync.first, signal.vsync.second],
            }
        results.append(entry)
    return results
