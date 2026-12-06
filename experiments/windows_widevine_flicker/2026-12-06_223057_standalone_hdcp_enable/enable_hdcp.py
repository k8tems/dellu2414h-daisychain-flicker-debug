"""Replay the first OPM HDCP-enable command for DISPLAY1."""

import argparse
import ctypes as C
from ctypes import wintypes as W
from hmac import compare_digest
from secrets import token_bytes
from struct import pack, unpack_from
import sys
from uuid import UUID

from opm_crypto import bind, encrypt_handshake, omac


DISPLAY = r"\\.\DISPLAY1"
OPM_VOS_OPM_SEMANTICS = 1
OPM_PROTECTION_TYPE_HDCP = 8
OPM_HDCP_ON = 1
OPM_GET_CONNECTOR_TYPE = UUID("81d0bfd5-6afe-48c2-99c0-95a08f97c5da").bytes_le
OPM_SET_PROTECTION_LEVEL = UUID("9bb9327c-4eb5-4727-9f00-b42b0919c0da").bytes_le
PTR = C.c_void_p
OUTPUT_ARRAY = C.POINTER(PTR)
HRESULT = C.c_int32


class MonitorInfoEx(C.Structure):
    _fields_ = [
        ("size", W.DWORD), ("monitor", W.RECT), ("work", W.RECT),
        ("flags", W.DWORD), ("device", W.WCHAR * 32),
    ]


def monitor_handle():
    user32 = C.WinDLL("user32", use_last_error=True)
    callback_type = C.WINFUNCTYPE(W.BOOL, W.HMONITOR, W.HDC, C.POINTER(W.RECT), W.LPARAM)
    enumerate_monitors = bind(user32, "EnumDisplayMonitors", W.BOOL,
                              W.HDC, C.POINTER(W.RECT), callback_type, W.LPARAM)
    get_info = bind(user32, "GetMonitorInfoW", W.BOOL, W.HMONITOR, C.POINTER(MonitorInfoEx))
    handles = []

    @callback_type
    def collect(handle, _dc, _rect, _data):
        handles.append(handle)
        return True

    if not enumerate_monitors(None, None, collect, 0):
        raise C.WinError(C.get_last_error())
    for handle in handles:
        info = MonitorInfoEx(C.sizeof(MonitorInfoEx))
        if not get_info(handle, C.byref(info)):
            raise C.WinError(C.get_last_error())
        if info.device.upper() == DISPLAY:
            return handle
    raise RuntimeError(f"{DISPLAY} is absent from the current desktop")


def method(output, slot, return_type, *argument_types):
    table = C.cast(output, C.POINTER(OUTPUT_ARRAY)).contents
    return C.WINFUNCTYPE(return_type, PTR, *argument_types)(table[slot])


def check_hresult(name, result):
    print(f"{name} -> 0x{result & 0xFFFFFFFF:08X}", flush=True)
    if result < 0:
        raise RuntimeError(f"{name} failed")


def initialize(output, free):
    start = method(output, 3, HRESULT, PTR, C.POINTER(PTR), C.POINTER(W.ULONG))
    finish = method(output, 4, HRESULT, PTR)
    nonce = C.create_string_buffer(16)
    certificate, size = PTR(), W.ULONG()
    check_hresult("StartInitialization", start(
        output, nonce, C.byref(certificate), C.byref(size)
    ))
    try:
        if not certificate or not size.value:
            raise RuntimeError("StartInitialization returned no certificate chain")
        certificate_chain = C.string_at(certificate, size.value)
    finally:
        free(certificate)

    key = token_bytes(16)
    sequences = token_bytes(8)
    status_sequence, command_sequence = unpack_from("<II", sequences)
    encrypted = encrypt_handshake(certificate_chain, nonce.raw + key + sequences)
    check_hresult("FinishInitialization", finish(output, encrypted))
    return key, status_sequence, command_sequence


def get_connector_type(output, key, sequence):
    get_information = method(output, 5, HRESULT, PTR, PTR)
    nonce = token_bytes(16)
    body = pack("<16s16sII4056s", nonce, OPM_GET_CONNECTOR_TYPE, sequence, 0, b"")
    response = C.create_string_buffer(4096)
    check_hresult("GetInformation (OPM_GET_CONNECTOR_TYPE)", get_information(
        output, omac(key, body) + body, response
    ))
    data = response.raw
    if not compare_digest(data[:16], omac(key, data[16:])):
        raise RuntimeError("Connector response has an invalid OMAC")
    size, returned_nonce, flags, connector = unpack_from("<I16sII", data, 16)
    if not 32 <= size <= 4076 or returned_nonce != nonce or flags:
        raise RuntimeError(f"Invalid connector response: size={size}, flags=0x{flags:X}")
    print(f"Connector type: {connector}", flush=True)


def probe(stop_before_configure):
    open_outputs = bind(C.WinDLL("dxva2.dll", winmode=0x800),
                        "OPMGetVideoOutputsFromHMONITOR", HRESULT, W.HMONITOR,
                        C.c_int, C.POINTER(W.ULONG), C.POINTER(OUTPUT_ARRAY))
    free = bind(C.WinDLL("ole32"), "CoTaskMemFree", None, PTR)
    monitor = monitor_handle()
    print(f"{DISPLAY} HMONITOR=0x{monitor:X}", flush=True)
    count, outputs = W.ULONG(), OUTPUT_ARRAY()
    check_hresult("OPMGetVideoOutputsFromHMONITOR", open_outputs(
        monitor, OPM_VOS_OPM_SEMANTICS, C.byref(count), C.byref(outputs)
    ))
    try:
        if not count.value or not outputs or not outputs[0]:
            raise RuntimeError("OPM returned no first video output")
        output = outputs[0]
        key, status_sequence, command_sequence = initialize(output, free)
        get_connector_type(output, key, status_sequence)
        payload = pack("<IIII", OPM_PROTECTION_TYPE_HDCP, OPM_HDCP_ON, 0, 0)
        body = pack("<16sII4056s", OPM_SET_PROTECTION_LEVEL, command_sequence,
                    len(payload), payload)
        command = omac(key, body) + body
        if stop_before_configure:
            print("HDCP-enable command prepared. Stopped before Configure.", flush=True)
            return

        configure = method(output, 7, HRESULT, PTR, W.ULONG, PTR)
        print("Calling Configure (OPM_SET_PROTECTION_LEVEL, HDCP ON)", flush=True)
        check_hresult("Configure", configure(output, command, 0, None))
    finally:
        try:
            if outputs:
                for output in outputs[:count.value]:
                    if output:
                        method(output, 2, W.ULONG)(output)
        finally:
            free(outputs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stop-before-configure", action="store_true",
                        help="exercise the handshake and query without enabling HDCP")
    args = parser.parse_args()
    if sys.platform != "win32" or C.sizeof(PTR) != 8:
        parser.error("requires 64-bit Windows Python")
    try:
        probe(args.stop_before_configure)
    except (AttributeError, OSError, RuntimeError) as error:
        print(error, file=sys.stderr, flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
