"""Read Pegasus device information through NVIDIA DisplayPort AUX."""

import argparse
import ctypes
from dataclasses import dataclass
from functools import partial
import sys
from time import sleep


BRANCH_ID_ADDRESS = 0x00503
# KtdpIsp.exe uses GProbe at 0x60 for both Pegasus branch IDs.
PEGASUS_BRANCH_PREFIXES = (b"PEGGG", b"Dp4320")
I2C_ADDRESS = 0x60

MIN_MEMORY_ADDRESS = 0x400000
MAX_MEMORY_ADDRESS = 0xFFFFFF
# The DDC reply's 7-bit length includes five bytes of framing.
MAX_GPROBE_MEMORY_REPLY = 0x7F - 5
# Keep requests below the framing limit to be cautious on this device.
MAX_MEMORY_REQUEST_SIZE = min(100, MAX_GPROBE_MEMORY_REPLY)
MEMORY_BOUNDARY_SIZE = 0x10000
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

GPROBE_READ_REGISTER = 0x06
GPROBE_READ_MEMORY = 0x52
GPROBE_PREFIX = b"\xC2\x00\x00"


class AuxError(RuntimeError):
    pass


@dataclass(frozen=True)
class GProbePacket:
    opcode: int
    frame: bytes
    reply_delay: float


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
    return partial(aux_transfer, aux_control), aux_connected_display_ids(query)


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


def aux_transfer(aux_control, display_id, command, address, count, payload=b""):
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
        status = aux_control(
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


def aux_probe_port(transfer):
    return transfer(NATIVE_AUX_READ, BRANCH_ID_ADDRESS, 6)


def aux_find_pegasus(transfer, display_ids):
    for display_id in display_ids:
        try:
            branch_id = aux_probe_port(partial(transfer, display_id))
        except AuxError as error:
            print(
                f"Display 0x{display_id:08X}: branch ID read failed ({error})",
                file=sys.stderr,
            )
            continue
        if branch_id.startswith(PEGASUS_BRANCH_PREFIXES):
            return display_id, branch_id
        print(f"Display 0x{display_id:08X}: branch ID {branch_id!r}", file=sys.stderr)
    raise AuxError("No supported Pegasus branch found on connected NVIDIA DisplayPort outputs")


def aux_read_gprobe_frame(transfer):
    header = transfer(I2C_READ_MOT, I2C_ADDRESS, 2)
    if header[0] != I2C_ADDRESS or not (header[1] & 0x80):
        raise AuxError(f"Unexpected GProbe DDC reply header: {header.hex(' ')}")
    remaining = (header[1] & 0x7F) + 1
    frame = bytearray(header)
    while remaining:
        count = min(remaining, AUX_CHUNK_SIZE)
        remaining -= count
        command = I2C_READ_MOT if remaining else I2C_READ
        frame.extend(transfer(command, I2C_ADDRESS, count))
    return bytes(frame)


def xor_bytes(initial, data):
    for value in data:
        initial ^= value
    return initial


def prepare_aux_packet(opcode, address, count=None):
    if opcode == GPROBE_READ_REGISTER:
        if count is not None or not 0 <= address <= 0xFFFF:
            raise ValueError("A register read takes only a 16-bit address")
        request = bytes([5, opcode]) + address.to_bytes(2, "big")
        reply_delay = 0.010
    elif opcode == GPROBE_READ_MEMORY:
        if count is None:
            raise ValueError("A memory read requires a byte count")
        validate_memory_range(address, count)
        if count > MAX_MEMORY_REQUEST_SIZE:
            raise ValueError(
                f"One memory request may read at most {MAX_MEMORY_REQUEST_SIZE} bytes"
            )
        request = (
            bytes([0x0B, opcode])
            + address.to_bytes(4, "big")
            + count.to_bytes(4, "big")
        )
        reply_delay = 0.020
    else:
        raise ValueError(f"Unsupported GProbe read opcode: 0x{opcode:02X}")

    # The wrapped request replaces the GProbe checksum with the outer XOR.
    # The inner length byte still counts the omitted inner checksum.
    length_byte = 0x80 | (request[0] + 2)
    frame = bytes([0x51, length_byte]) + GPROBE_PREFIX + request
    frame += bytes([xor_bytes(I2C_ADDRESS, frame)])
    return GProbePacket(opcode, frame, reply_delay)


def gprobe_exchange(transfer, packet):
    # Send the GProbe read command over I²C before fetching its reply.
    transfer(I2C_WRITE, I2C_ADDRESS, len(packet.frame), packet.frame)
    sleep(packet.reply_delay)

    reply = aux_read_gprobe_frame(transfer)
    if len(reply) < 8 or reply[2:5] != GPROBE_PREFIX:
        raise AuxError(f"Unexpected GProbe DDC reply prefix: {reply.hex(' ')}")
    # The response checksum covers the inner bytes and excludes the prefix.
    reply_seed = I2C_ADDRESS ^ 0x92 ^ reply[1]
    if xor_bytes(reply_seed, reply[5:]) != 0:
        raise AuxError(f"GProbe DDC reply checksum mismatch: {reply.hex(' ')}")

    body = reply[5:-1]
    if body[0] != len(body) + 1 or body[1] != packet.opcode:
        raise AuxError(f"Unexpected GProbe reply size or opcode: {body.hex(' ')}")
    return body


def gprobe_read_register(transfer, register):
    packet = prepare_aux_packet(GPROBE_READ_REGISTER, register)
    reply = gprobe_exchange(transfer, packet)
    if len(reply) < 6:
        raise AuxError(f"GProbe register reply is too short: {reply.hex(' ')}")
    return int.from_bytes(reply[4:6], "big")


def validate_memory_range(address, count):
    if count < 1:
        raise ValueError("Memory read size must be positive")
    last_address = address + count - 1
    if address < MIN_MEMORY_ADDRESS or last_address > MAX_MEMORY_ADDRESS:
        raise ValueError("The entire memory read must fit within 0x400000–0xFFFFFF")


def plan_memory_reads(address, count):
    validate_memory_range(address, count)
    blocks = []
    while count:
        bytes_to_boundary = MEMORY_BOUNDARY_SIZE - (address % MEMORY_BOUNDARY_SIZE)
        block_size = min(count, MAX_MEMORY_REQUEST_SIZE, bytes_to_boundary)
        blocks.append((address, block_size))
        address += block_size
        count -= block_size
    return blocks


def gprobe_read_memory_block(transfer, address, count):
    # Memory reads might reach some registers, but we haven't verified that on
    # Pegasus. Play it safe and use gprobe_read_register() for register addresses.
    packet = prepare_aux_packet(GPROBE_READ_MEMORY, address, count)
    reply = gprobe_exchange(transfer, packet)
    data = reply[2:]
    if len(data) != count:
        print(
            f"Warning: GProbe read at 0x{address:08X} requested {count} bytes, "
            f"received {len(data)}",
            file=sys.stderr,
        )
    return data


def gprobe_read_memory(transfer, address, count):
    data = bytearray()
    for block_address, block_size in plan_memory_reads(address, count):
        block = gprobe_read_memory_block(transfer, block_address, block_size)
        if len(block) != block_size:
            raise AuxError(
                f"Incomplete memory range at 0x{block_address:08X}: "
                f"expected {block_size} bytes, received {len(block)}"
            )
        data.extend(block)
    return bytes(data)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("probe", help="read the DPCD branch ID")
    register = commands.add_parser("register", help="issue a GProbe register read")
    register.add_argument("address", type=lambda value: int(value, 0))
    memory = commands.add_parser("memory", help="issue a bounded GProbe memory read")
    memory.add_argument("address", type=lambda value: int(value, 0))
    memory.add_argument("count", type=lambda value: int(value, 0))
    args = parser.parse_args()
    try:
        if args.command == "memory":
            validate_memory_range(args.address, args.count)
        if args.command == "register" and not 0 <= args.address <= 0xFFFF:
            raise ValueError("Register address must fit in 16 bits")
    except ValueError as error:
        parser.error(str(error))
    return args


def main():
    args = parse_args()
    try:
        transfer, display_ids = aux_initialize()
        display_id, branch_id = aux_find_pegasus(transfer, display_ids)
        branch_name = branch_id.rstrip(b"\0").decode("ascii", errors="backslashreplace")
        print(
            f"Display 0x{display_id:08X}: branch ID {branch_name}",
            file=sys.stdout if args.command == "probe" else sys.stderr,
        )
        transfer = partial(transfer, display_id)

        if args.command == "register":
            value = gprobe_read_register(transfer, args.address)
            print(f"0x{value:04X}")
        elif args.command == "memory":
            data = gprobe_read_memory(transfer, args.address, args.count)
            print(data.hex(" "))
    except (AuxError, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

