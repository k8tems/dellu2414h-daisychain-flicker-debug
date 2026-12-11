"""Read Pegasus device information through NVIDIA DisplayPort AUX."""

import argparse
import ctypes
from datetime import datetime
import json
from pathlib import Path
import sys
from time import sleep


DISPLAY_ID = 0x80061082
BRANCH_ID_ADDRESS = 0x00503
PEGASUS_APP_ID = b"PEGGG"
I2C_ADDRESS = 0x60

MIN_MEMORY_ADDRESS = 0x400000
MAX_MEMORY_ADDRESS = 0xFFFFFF
# The DDC reply's 7-bit length includes five bytes of framing.
MAX_MEMORY_COUNT = 0x7F - 5
AUX_CHUNK_SIZE = 16

NVAPI_INITIALIZE = 0x0150E828
NVAPI_DP_AUX_CHANNEL_CONTROL = 0x8EB56969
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


class NvidiaAux:
    def __init__(self, trace):
        if sys.platform != "win32" or ctypes.sizeof(ctypes.c_void_p) != 8:
            raise AuxError("This experiment requires 64-bit Python on Windows")
        if ctypes.sizeof(NvAuxRequest) != NV_DP_AUX_REQUEST_SIZE:
            raise AuxError("Unexpected NVIDIA AUX request layout")

        self.trace = trace
        # LOAD_LIBRARY_SEARCH_SYSTEM32
        self.library = ctypes.CDLL("nvapi64.dll", winmode=0x00000800)
        query = self.library.nvapi_QueryInterface
        query.argtypes = [ctypes.c_uint32]
        query.restype = ctypes.c_void_p

        init_pointer = query(NVAPI_INITIALIZE)
        aux_pointer = query(NVAPI_DP_AUX_CHANNEL_CONTROL)
        if not init_pointer or not aux_pointer:
            raise AuxError("Required NVAPI entry point is unavailable")
        initialize = ctypes.CFUNCTYPE(ctypes.c_int32)(init_pointer)
        self.aux_control = ctypes.CFUNCTYPE(
            ctypes.c_int32,
            ctypes.c_uint32,
            ctypes.POINTER(NvAuxRequest),
            ctypes.c_uint32,
        )(aux_pointer)
        status = initialize()
        if status != 0:
            raise AuxError(f"NvAPI_Initialize returned {status}")

    def transfer(self, command, address, count, payload=b""):
        if not 1 <= count <= AUX_CHUNK_SIZE:
            raise ValueError("An AUX transfer must be 1–16 bytes")
        if payload and len(payload) != count:
            raise ValueError("Payload length differs from transfer length")

        for attempt in range(AUX_ATTEMPTS):
            request = NvAuxRequest()
            request.version = NV_DP_AUX_REQUEST_VERSION
            request.display_id = DISPLAY_ID
            request.command = command
            request.address = address
            request.length_minus_one = count - 1
            if payload:
                request.data[:count] = payload
            status = self.aux_control(
                DISPLAY_ID, ctypes.byref(request), NV_DP_AUX_REQUEST_SIZE
            )
            received = bytes(request.data[:count])
            self.trace.append({
                "command": command,
                "address": f"0x{address:X}",
                "count": count,
                "sent_hex": payload.hex(" "),
                "received_hex": (
                    received.hex(" ")
                    if not payload and status == 0 and request.result == 0
                    else None
                ),
                "nvapi_status": status,
                "aux_result": request.result,
            })
            if status != 0:
                raise AuxError(f"NVAPI AUX command {command} returned {status}")
            if request.result == 0:
                return received
            if request.result != NV_AUX_RETRY or attempt == AUX_ATTEMPTS - 1:
                raise AuxError(
                    f"AUX command {command} returned result 0x{request.result:X}"
                )
            sleep(0.3)

    def probe_port(self):
        return self.transfer(NATIVE_AUX_READ, BRANCH_ID_ADDRESS, 6)

    def read_gprobe_frame(self):
        header = self.transfer(I2C_READ_MOT, I2C_ADDRESS, 2)
        if header[0] != I2C_ADDRESS or not (header[1] & 0x80):
            raise AuxError(f"Unexpected GProbe DDC reply header: {header.hex(' ')}")
        remaining = (header[1] & 0x7F) + 1
        frame = bytearray(header)
        while remaining:
            count = min(remaining, AUX_CHUNK_SIZE)
            remaining -= count
            command = I2C_READ_MOT if remaining else I2C_READ
            frame.extend(self.transfer(command, I2C_ADDRESS, count))
        return bytes(frame)


def xor_bytes(initial, data):
    for value in data:
        initial ^= value
    return initial


def gprobe_exchange(nvaux, request, delay):
    # The wrapped request replaces the GProbe checksum with the outer XOR.
    # The inner length byte still counts the omitted inner checksum.
    length_byte = 0x80 | (request[0] + 2)
    frame = bytes([0x51, length_byte]) + GPROBE_PREFIX + request
    frame += bytes([xor_bytes(I2C_ADDRESS, frame)])
    # Send the GProbe read command over I²C before fetching its reply.
    nvaux.transfer(I2C_WRITE, I2C_ADDRESS, len(frame), frame)
    sleep(delay)

    reply = nvaux.read_gprobe_frame()
    if len(reply) < 8 or reply[2:5] != GPROBE_PREFIX:
        raise AuxError(f"Unexpected GProbe DDC reply prefix: {reply.hex(' ')}")
    # The response checksum covers the inner bytes and excludes the prefix.
    reply_seed = I2C_ADDRESS ^ 0x92 ^ reply[1]
    if xor_bytes(reply_seed, reply[5:]) != 0:
        raise AuxError(f"GProbe DDC reply checksum mismatch: {reply.hex(' ')}")

    body = reply[5:-1]
    if body[0] != len(body) + 1 or body[1] != request[1]:
        raise AuxError(f"Unexpected GProbe reply size or opcode: {body.hex(' ')}")
    return body


def gprobe_read_register(nvaux, register):
    if not 0 <= register <= 0xFFFF:
        raise ValueError("Register address must fit in 16 bits")
    request = bytes([5, GPROBE_READ_REGISTER]) + register.to_bytes(2, "big")
    reply = gprobe_exchange(nvaux, request, delay=0.010)
    if len(reply) < 6:
        raise AuxError(f"GProbe register reply is too short: {reply.hex(' ')}")
    return int.from_bytes(reply[4:6], "big")


def validate_memory_range(address, count):
    if not 1 <= count <= MAX_MEMORY_COUNT:
        raise ValueError(f"One GProbe reply can carry 1–{MAX_MEMORY_COUNT} memory bytes")
    last_address = address + count - 1
    if address < MIN_MEMORY_ADDRESS or last_address > MAX_MEMORY_ADDRESS:
        raise ValueError("The entire memory read must fit within 0x400000–0xFFFFFF")


def gprobe_read_memory(nvaux, address, count):
    # Memory reads might reach some registers, but we haven't verified that on
    # Pegasus. Play it safe and use gprobe_read_register() for register addresses.
    validate_memory_range(address, count)
    request = (
        bytes([0x0B, GPROBE_READ_MEMORY])
        + address.to_bytes(4, "big")
        + count.to_bytes(4, "big")
    )
    reply = gprobe_exchange(nvaux, request, delay=0.020)
    data = reply[2:]
    if len(data) != count:
        print(
            f"Warning: GProbe read at 0x{address:08X} requested {count} bytes, "
            f"received {len(data)}",
            file=sys.stderr,
        )
    return data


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
    started = datetime.now().astimezone()
    record = {
        "started": started.isoformat(),
        "display_id": f"0x{DISPLAY_ID:08X}",
        "arguments": vars(args),
        "transfers": [],
    }
    try:
        nvaux = NvidiaAux(record["transfers"])
        branch_id = nvaux.probe_port()
        record["branch_id_hex"] = branch_id.hex(" ")
        record["branch_id"] = branch_id.rstrip(b"\0").decode("ascii", errors="replace")
        if not branch_id.startswith(PEGASUS_APP_ID):
            raise AuxError(f"Expected Pegasus App at the fixed display ID: {branch_id!r}")

        if args.command == "register":
            value = gprobe_read_register(nvaux, args.address)
            record["register_value"] = f"0x{value:04X}"
        elif args.command == "memory":
            data = gprobe_read_memory(nvaux, args.address, args.count)
            record["memory_hex"] = data.hex(" ")
            record["returned_count"] = len(data)
            if args.address == 0x43FFEC and args.count == 11:
                record["pegasus_trailer_signature"] = data[4:8] == b"PEGG"
    except (AuxError, OSError) as error:
        record["error"] = str(error)

    artifacts = Path(__file__).resolve().parent / "artifacts"
    artifact = artifacts / f"{started:%Y-%m-%d_%H%M%S_%f}_{args.command}.json"
    artifact.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(f"Evidence: {artifact}")
    if "error" in record:
        print(record["error"], file=sys.stderr)
        return 1
    print(record.get("memory_hex", record.get("register_value", record["branch_id"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

