"""Read Pegasus device information through NVIDIA DisplayPort AUX."""

import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import sleep
from tqdm import tqdm
import db
import dp_aux as aux
from dp_aux import AuxError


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
DUMP_FILL_BYTE = 0xFF
AUX_PACKET_REPLY_DELAY = 0.03

GPROBE_READ_REGISTER = 0x06
GPROBE_READ_MEMORY = 0x52
GPROBE_PREFIX = b"\xC2\x00\x00"

@dataclass(frozen=True)
class GProbePacket:
    opcode: int
    frame: bytes


def read_aux_branch_id(display_id):
    return aux.aux_transfer(display_id, aux.NATIVE_AUX_READ, BRANCH_ID_ADDRESS, 6)


def get_pegasus_aux_ids(display_ids):
    for display_id in display_ids:
        try:
            branch_id = read_aux_branch_id(display_id)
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


def gprobe_read_frame(display_id):
    """Read the raw GProbe DDC frame over I²C-over-AUX."""
    header = aux.aux_read_i2c(display_id, I2C_ADDRESS, 2, more=True)
    if len(header) != 2 or header[0] != I2C_ADDRESS or not (header[1] & 0x80):
        raise AuxError(f"Unexpected GProbe DDC reply header: {header.hex(' ')}")
    remaining = (header[1] & 0x7F) + 1
    return header + aux.aux_read_i2c(display_id, I2C_ADDRESS, remaining)


def xor_bytes(initial, data):
    for value in data:
        initial ^= value
    return initial


def decode_gprobe_frame(reply):
    if len(reply) < 8 or reply[2:5] != GPROBE_PREFIX:
        raise AuxError(f"Unexpected GProbe DDC reply prefix: {reply.hex(' ')}")
    # The response checksum covers the inner bytes and excludes the prefix.
    reply_seed = I2C_ADDRESS ^ 0x92 ^ reply[1]
    if xor_bytes(reply_seed, reply[5:]) != 0:
        raise AuxError(f"GProbe DDC reply checksum mismatch: {reply.hex(' ')}")

    body = reply[5:-1]
    if body[0] != len(body) + 1:
        raise AuxError(f"Unexpected GProbe reply size: {body.hex(' ')}")
    return body


def prepare_gprobe_packet(opcode, address, count=None):
    if opcode == GPROBE_READ_REGISTER:
        if count is not None or not 0 <= address <= 0xFFFF:
            raise ValueError("A register read takes only a 16-bit address")
        request = bytes([5, opcode]) + address.to_bytes(2, "big")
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
    else:
        raise ValueError(f"Unsupported GProbe read opcode: 0x{opcode:02X}")

    # The wrapped request replaces the GProbe checksum with the outer XOR.
    # The inner length byte still counts the omitted inner checksum.
    length_byte = 0x80 | (request[0] + 2)
    frame = bytes([0x51, length_byte]) + GPROBE_PREFIX + request
    frame += bytes([xor_bytes(I2C_ADDRESS, frame)])
    return GProbePacket(opcode, frame)


def gprobe_exchange(display_id, packet):
    # Send the GProbe read command over I²C before fetching its reply.
    aux.aux_transfer(display_id, aux.I2C_WRITE, I2C_ADDRESS, len(packet.frame), packet.frame)
    sleep(AUX_PACKET_REPLY_DELAY)

    body = decode_gprobe_frame(gprobe_read_frame(display_id))
    if body[1] != packet.opcode:
        raise AuxError(
            f"Unexpected GProbe reply opcode 0x{body[1]:02X}, expected 0x{packet.opcode:02X}"
        )
    return body


def gprobe_read_register(display_id, register):
    packet = prepare_gprobe_packet(GPROBE_READ_REGISTER, register)
    reply = gprobe_exchange(display_id, packet)
    if len(reply) < 6:
        raise AuxError(f"GProbe register reply is too short: {reply.hex(' ')}")
    return int.from_bytes(reply[4:6], "big")


def validate_memory_range(address, count):
    if count < 1:
        raise ValueError("Memory read size must be positive")
    last_address = address + count - 1
    if address < MIN_MEMORY_ADDRESS or last_address > MAX_MEMORY_ADDRESS:
        raise ValueError("The entire memory read must fit within 0x400000–0xFFFFFF")


def plan_memory_reads(
    address, count, *, block_limit=MAX_MEMORY_REQUEST_SIZE, boundary_size=MEMORY_BOUNDARY_SIZE
):
    validate_memory_range(address, count)
    if block_limit < 1 or boundary_size < 1:
        raise ValueError("Block limit and boundary size must be positive")
    blocks = []
    while count:
        bytes_to_boundary = boundary_size - (address % boundary_size)
        block_size = min(count, block_limit, bytes_to_boundary)
        blocks.append((address, block_size))
        address += block_size
        count -= block_size
    return blocks


def gprobe_read_memory_block(display_id, address, count):
    # Each memory block is constrained to 122 bytes max.
    # if you want to read more, you need to wrap this function and iterate

    # Memory reads might reach some registers, but we haven't verified that on
    # Pegasus. Play it safe and use gprobe_read_register() for register addresses.
    packet = prepare_gprobe_packet(GPROBE_READ_MEMORY, address, count)
    reply = gprobe_exchange(display_id, packet)
    data = reply[2:]
    if len(data) != count:
        print(
            f"Warning: GProbe read at 0x{address:08X} requested {count} bytes, "
            f"received {len(data)}",
            file=sys.stderr,
        )
    return data


def gprobe_read_memory(display_id, address, count):
    plan = plan_memory_reads(address, count)

    data = bytearray()
    with tqdm(
        total=count, desc="Reading memory", unit="B", unit_scale=True,
        file=sys.stderr, disable=None,
    ) as progress:
        for block_address, block_size in plan:
            block = gprobe_read_memory_block(display_id, block_address, block_size)
            if len(block) != block_size:
                raise AuxError(
                    f"Incomplete memory range at 0x{block_address:08X}: "
                    f"expected {block_size} bytes, received {len(block)}"
                )
            data.extend(block)
            progress.update(len(block))
    return bytes(data)


def iter_verified_blocks(display_id, plan):
    for address, size in plan:
        try:
            data = gprobe_read_memory_block(display_id, address, size)
        except AuxError as error:
            print(f"Memory block at 0x{address:08X}: {error}", file=sys.stderr)
            continue
        # The block reader already warns when the reply length differs.
        if len(data) == size:
            yield address, size, data


def find_missing_regions(address, count, saved_ranges):
    if not 1 <= count <= MAX_MEMORY_ADDRESS - MIN_MEMORY_ADDRESS + 1:
        raise ValueError("Invalid capture size in database")
    end = address + count
    next_address = address
    missing = []
    for start, size in sorted(saved_ranges):
        if size <= 0:
            raise ValueError(f"Invalid capture block at 0x{start:08X}")
        covered_start = max(address, start)
        covered_end = min(end, start + size)
        if covered_end <= covered_start:
            continue
        if covered_start > next_address:
            missing.append({"address": next_address, "size": covered_start - next_address})
        next_address = max(next_address, covered_end)
    if next_address < end:
        missing.append({"address": next_address, "size": end - next_address})
    return missing


def export_capture(path, capture_id=None):
    with db.open_capture(path, read_only=True) as connection:
        cursor = connection.cursor()
        address, count, _, _ = db.load_capture_metadata(cursor, capture_id)
        saved = db.load_blocks(cursor)

    missing = find_missing_regions(address, count, saved)
    image = bytearray([DUMP_FILL_BYTE]) * count
    for (start, size), block in sorted(saved.items()):
        first = max(address, start)
        end = min(address + count, start + size)
        if first < end:
            image[first - address:end - address] = block[first - start:end - start]

    binary = path.with_suffix(".bin")
    gaps = path.with_suffix(".missing.json")
    if path.resolve() in (binary.resolve(), gaps.resolve()):
        raise ValueError("The capture database path conflicts with an export file")
    binary.write_bytes(image)
    gaps.write_text(json.dumps({
        "address": address,
        "size": count,
        "fill_byte": DUMP_FILL_BYTE,
        "binary_sha256": sha256(image).hexdigest(),
        "missing": missing,
    }, indent=2) + "\n", encoding="utf-8")
    print(f"Exported {binary} ({sum(gap['size'] for gap in missing)} missing bytes)")
    print(f"Missing ranges: {gaps}")
    return bool(missing)


def connect_pegasus(*, probe_only=False):
    display_id, branch_id = get_pegasus_aux_ids(aux.aux_initialize())
    branch_name = branch_id.rstrip(b"\0").decode("ascii", errors="backslashreplace")
    print(
        f"Display 0x{display_id:08X}: branch ID {branch_name}",
        file=sys.stdout if probe_only else sys.stderr,
    )
    return display_id


def get_missing_blocks(cursor, address, count):
    saved = db.load_block_ranges(cursor, address, count)
    return [
        block
        for gap in find_missing_regions(address, count, saved)
        for block in plan_memory_reads(gap["address"], gap["size"])
    ]


def run_capture(path, address, count):
    validate_memory_range(address, count)
    metadata = (address, count, MAX_MEMORY_REQUEST_SIZE, MEMORY_BOUNDARY_SIZE)
    if not path.parent.is_dir():
        raise ValueError(f"Capture directory does not exist: {path.parent}")
    with db.open_capture(path) as connection:
        cursor = connection.cursor()
        with connection:
            cursor.execute("BEGIN IMMEDIATE")
            capture_id = db.record_capture(cursor, metadata)
        missing = get_missing_blocks(cursor, address, count)
        print(f"Capture {capture_id}: {path} ({len(missing)} blocks to read)", flush=True)
        if not missing:
            return capture_id
        display_id = connect_pegasus()
        for start, size, data in iter_verified_blocks(display_id, missing):
            with connection:
                # Another dump may have saved part of this block during the read.
                cursor.execute("BEGIN IMMEDIATE")
                saved = db.load_block_ranges(cursor, start, size)
                unread = []
                for gap in find_missing_regions(start, size, saved):
                    offset = gap["address"] - start
                    gap_size = gap["size"]
                    unread.append((gap["address"], gap_size, data[offset:offset + gap_size]))
                db.store_blocks(cursor, unread)
        return capture_id


def parse_args():
    def integer(value):
        return int(value, 0)

    def add_memory_range_arguments(command):
        command.add_argument("address", type=integer)
        command.add_argument("count", type=integer)

    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("probe", help="read the DPCD branch ID")
    register = commands.add_parser("register", help="issue a GProbe register read")
    register.add_argument("address", type=integer)

    memory = commands.add_parser("memory", help="read a complete GProbe memory range to stdout")
    add_memory_range_arguments(memory)
    dump = commands.add_parser("dump", help="capture or resume a GProbe memory range in SQLite")
    add_memory_range_arguments(dump)
    dump.add_argument("database", type=Path)

    export = commands.add_parser("export", help="export a capture without opening NVAPI")
    export.add_argument("database", type=Path)
    args = parser.parse_args()
    try:
        if args.command in ("memory", "dump"):
            validate_memory_range(args.address, args.count)
        if args.command == "register" and not 0 <= args.address <= 0xFFFF:
            raise ValueError("Register address must fit in 16 bits")
    except ValueError as error:
        parser.error(str(error))
    return args


def main():
    args = parse_args()
    try:
        if args.command == "dump":
            capture_id = run_capture(args.database, args.address, args.count)
            return int(export_capture(args.database, capture_id))
        if args.command == "export":
            return int(export_capture(args.database))
        display_id = connect_pegasus(probe_only=args.command == "probe")

        if args.command == "register":
            value = gprobe_read_register(display_id, args.address)
            print(f"0x{value:04X}")
        elif args.command == "memory":
            data = gprobe_read_memory(display_id, args.address, args.count)
            print(data.hex(" "))
    except (AuxError, OSError, ValueError, db.CaptureError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

