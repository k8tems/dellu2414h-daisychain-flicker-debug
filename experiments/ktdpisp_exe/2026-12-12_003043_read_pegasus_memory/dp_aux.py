"""NVIDIA DisplayPort AUX transport for Windows."""

import ctypes
import sys
from time import sleep


AUX_CHUNK_SIZE = 16

NVAPI_INITIALIZE = 0x0150E828
NVAPI_ENUM_PHYSICAL_GPUS = 0xE5AC921F
NVAPI_GPU_GET_CONNECTED_DISPLAY_IDS = 0x0078DBA2
NVAPI_DP_AUX_CHANNEL_CONTROL = 0x8EB56969
NVAPI_MAX_PHYSICAL_GPUS = 64
NV_MONITOR_CONN_TYPE_DP = 7
NV_DISPLAY_IS_CONNECTED = 1 << 6
NV_DP_AUX_REQUEST_VERSION = 0x00010028
NV_DP_AUX_REQUEST_SIZE = 0x68

NATIVE_AUX_READ = 1
I2C_WRITE = 2
I2C_READ = 3
I2C_READ_MOT = 6
NV_AUX_RETRY = 2
AUX_ATTEMPTS = 2

_nvapi_aux_control = None


class AuxError(RuntimeError):
    pass


class NvAuxRequest(ctypes.Structure):
    _fields_ = [
        ("version", ctypes.c_uint32),
        ("display_id", ctypes.c_uint32),
        ("command", ctypes.c_uint32),
        ("address", ctypes.c_uint32),
        ("data", ctypes.c_uint8 * AUX_CHUNK_SIZE),
        ("length_minus_one", ctypes.c_uint32),
        ("result", ctypes.c_uint32),
        ("reserved", ctypes.c_uint8 * 0x40),
    ]


class NvGpuDisplayId(ctypes.Structure):
    _fields_ = [
        ("version", ctypes.c_uint32),
        ("connector_type", ctypes.c_int32),
        ("display_id", ctypes.c_uint32),
        ("flags", ctypes.c_uint32),
    ]


def aux_initialize():
    global _nvapi_aux_control
    if sys.platform != "win32" or ctypes.sizeof(ctypes.c_void_p) != 8:
        raise AuxError("This experiment requires 64-bit Python on Windows")
    if ctypes.sizeof(NvAuxRequest) != NV_DP_AUX_REQUEST_SIZE:
        raise AuxError("Unexpected NVIDIA AUX request layout")

    # LOAD_LIBRARY_SEARCH_SYSTEM32
    library = ctypes.CDLL("nvapi64.dll", winmode=0x00000800)
    query = library.nvapi_QueryInterface
    query.argtypes = [ctypes.c_uint32]
    query.restype = ctypes.c_void_p

    init_pointer = query(NVAPI_INITIALIZE)
    aux_pointer = query(NVAPI_DP_AUX_CHANNEL_CONTROL)
    if not init_pointer or not aux_pointer:
        raise AuxError("Required NVAPI entry point is unavailable")
    initialize = ctypes.CFUNCTYPE(ctypes.c_int32)(init_pointer)
    aux_control = ctypes.CFUNCTYPE(
        ctypes.c_int32,
        ctypes.c_uint32,
        ctypes.POINTER(NvAuxRequest),
        ctypes.c_uint32,
    )(aux_pointer)
    status = initialize()
    if status != 0:
        raise AuxError(f"NvAPI_Initialize returned {status}")
    _nvapi_aux_control = aux_control
    return aux_connected_display_ids(query)


def aux_connected_display_ids(query):
    enum_pointer = query(NVAPI_ENUM_PHYSICAL_GPUS)
    display_pointer = query(NVAPI_GPU_GET_CONNECTED_DISPLAY_IDS)
    if not enum_pointer or not display_pointer:
        raise AuxError("NVAPI display enumeration entry point is unavailable")

    enum_gpus = ctypes.CFUNCTYPE(
        ctypes.c_int32, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_uint32)
    )(enum_pointer)
    get_displays = ctypes.CFUNCTYPE(
        ctypes.c_int32,
        ctypes.c_void_p,
        ctypes.POINTER(NvGpuDisplayId),
        ctypes.POINTER(ctypes.c_uint32),
        ctypes.c_uint32,
    )(display_pointer)
    handles = (ctypes.c_void_p * NVAPI_MAX_PHYSICAL_GPUS)()
    gpu_count = ctypes.c_uint32()
    status = enum_gpus(handles, ctypes.byref(gpu_count))
    if status != 0:
        raise AuxError(f"NvAPI_EnumPhysicalGPUs returned {status}")

    display_ids = []
    for handle in handles[:gpu_count.value]:
        count = ctypes.c_uint32()
        status = get_displays(handle, None, ctypes.byref(count), 0)
        if status != 0:
            raise AuxError(
                f"NvAPI_GPU_GetConnectedDisplayIds count query returned {status}"
            )
        if count.value == 0:
            continue
        displays = (NvGpuDisplayId * count.value)()
        for display in displays:
            display.version = (1 << 16) | ctypes.sizeof(NvGpuDisplayId)
        status = get_displays(handle, displays, ctypes.byref(count), 0)
        if status != 0:
            raise AuxError(f"NvAPI_GPU_GetConnectedDisplayIds returned {status}")
        for display in displays[:count.value]:
            if (
                display.connector_type == NV_MONITOR_CONN_TYPE_DP
                and display.flags & NV_DISPLAY_IS_CONNECTED
            ):
                display_ids.append(display.display_id)
    return list(dict.fromkeys(display_ids))


def aux_transfer(display_id, command, address, count, payload=b""):
    if _nvapi_aux_control is None:
        raise AuxError("NVAPI AUX is not initialized")
    if not 1 <= count <= AUX_CHUNK_SIZE:
        raise ValueError("An AUX transfer must be 1–16 bytes")
    if payload and len(payload) != count:
        raise ValueError("Payload length differs from transfer length")

    for attempt in range(AUX_ATTEMPTS):
        request = NvAuxRequest()
        request.version = NV_DP_AUX_REQUEST_VERSION
        request.display_id = display_id
        request.command = command
        request.address = address
        request.length_minus_one = count - 1
        if payload:
            request.data[:count] = payload
        status = _nvapi_aux_control(
            display_id, ctypes.byref(request), NV_DP_AUX_REQUEST_SIZE
        )
        if status != 0:
            raise AuxError(f"NVAPI AUX command {command} returned {status}")
        if request.result == 0:
            return bytes(request.data[:count])
        if request.result != NV_AUX_RETRY or attempt == AUX_ATTEMPTS - 1:
            raise AuxError(
                f"AUX command {command} returned result 0x{request.result:X}"
            )
        sleep(0.3)


def aux_read_i2c(display_id, address, count, *, more=False):
    data = bytearray()
    while count:
        size = min(count, AUX_CHUNK_SIZE)
        count -= size
        command = I2C_READ_MOT if count or more else I2C_READ
        data.extend(aux_transfer(display_id, command, address, size))
    return bytes(data)
