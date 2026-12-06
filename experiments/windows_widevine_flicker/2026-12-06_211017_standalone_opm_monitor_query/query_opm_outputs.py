"""Replay the observed OPM calls for DISPLAY1 followed by DISPLAY2."""

import ctypes as C
from ctypes import wintypes as W
import csv
import sys
from time import perf_counter


OPM_VOS_OPM_SEMANTICS = 1
LOAD_LIBRARY_SEARCH_SYSTEM32 = 0x00000800
REPLAY_DISPLAYS = (r"\\.\DISPLAY1", r"\\.\DISPLAY2")


class MonitorInfoEx(C.Structure):
    _fields_ = [
        ("size", W.DWORD),
        ("monitor", W.RECT),
        ("work", W.RECT),
        ("flags", W.DWORD),
        ("device", W.WCHAR * 32),
    ]


def replay_monitors():
    user32 = C.WinDLL("user32", use_last_error=True)
    callback_type = C.WINFUNCTYPE(
        W.BOOL, W.HMONITOR, W.HDC, C.POINTER(W.RECT), W.LPARAM
    )
    enum_monitors = user32.EnumDisplayMonitors
    enum_monitors.argtypes = [W.HDC, C.POINTER(W.RECT), callback_type, W.LPARAM]
    enum_monitors.restype = W.BOOL
    get_monitor_info = user32.GetMonitorInfoW
    get_monitor_info.argtypes = [W.HMONITOR, C.POINTER(MonitorInfoEx)]
    get_monitor_info.restype = W.BOOL
    handles = []

    @callback_type
    def collect(monitor, _dc, _rectangle, _data):
        handles.append(monitor)
        return True

    C.set_last_error(0)
    if not enum_monitors(None, None, collect, 0):
        error = C.get_last_error()
        raise OSError(f"EnumDisplayMonitors failed (last error {error})")

    monitors_by_name = {}
    for handle in handles:
        info = MonitorInfoEx()
        info.size = C.sizeof(info)
        if not get_monitor_info(handle, C.byref(info)):
            raise C.WinError(C.get_last_error())
        rect = info.monitor
        monitors_by_name[info.device.upper()] = (
            handle, rect.left, rect.top, rect.right, rect.bottom
        )

    missing = [name for name in REPLAY_DISPLAYS if name not in monitors_by_name]
    if missing:
        raise RuntimeError(f"Replay display not found: {', '.join(missing)}")
    return [(name, *monitors_by_name[name]) for name in REPLAY_DISPLAYS]


def query_monitors(monitors):
    output_array = C.POINTER(C.c_void_p)
    query = C.WinDLL(
        "dxva2.dll", winmode=LOAD_LIBRARY_SEARCH_SYSTEM32
    ).OPMGetVideoOutputsFromHMONITOR
    query.argtypes = [W.HMONITOR, C.c_int, C.POINTER(W.ULONG), C.POINTER(output_array)]
    query.restype = C.c_int32  # HRESULT

    free_array = C.WinDLL("ole32").CoTaskMemFree
    free_array.argtypes = [C.c_void_p]
    free_array.restype = None
    release_type = C.WINFUNCTYPE(W.ULONG, C.c_void_p)

    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("display", "hmonitor", "left", "top", "right", "bottom",
                     "semantics", "hresult", "output_count", "call_ms"))
    sys.stdout.flush()
    all_succeeded = True
    for display, monitor, *rectangle in monitors:
        count = W.ULONG()
        outputs = output_array()
        start = perf_counter()
        result = query(monitor, OPM_VOS_OPM_SEMANTICS, C.byref(count), C.byref(outputs))
        elapsed_ms = (perf_counter() - start) * 1000

        if result >= 0:
            try:
                if count.value and not outputs:
                    raise RuntimeError("OPM returned an output count with a null array")
                for index in range(count.value):
                    output = outputs[index]
                    if output:
                        vtable = C.cast(output, C.POINTER(output_array)).contents
                        release_type(vtable[2])(output)  # IUnknown::Release
            finally:
                free_array(outputs)

        writer.writerow((display, f"0x{monitor:X}", *rectangle, OPM_VOS_OPM_SEMANTICS,
                         f"0x{result & 0xFFFFFFFF:08X}", count.value if result >= 0 else "",
                         f"{elapsed_ms:.3f}"))
        sys.stdout.flush()
        all_succeeded &= result >= 0
    return all_succeeded


def main():
    if sys.platform != "win32":
        print("This probe requires Windows.", file=sys.stderr)
        return 1
    try:
        return 0 if query_monitors(replay_monitors()) else 1
    except (AttributeError, OSError, RuntimeError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
