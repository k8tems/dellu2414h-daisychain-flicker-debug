"""Check EDID blocks and the specific x86 startup candidates from the survey."""

import json
import re
import struct

from helpers.project import artifacts_directory, pm25ld020_firmware_path


def block_check(data, offset):
    block = data[offset:offset + 128]
    return {
        "offset": offset,
        "size": len(block),
        "checksum_mod_256": sum(block) % 256,
        "first_byte": block[0],
    }


def check_edid(data, offset):
    block = data[offset:offset + 128]
    manufacturer = int.from_bytes(block[8:10], "big")
    return {
        **block_check(data, offset),
        "version": list(block[18:20]),
        "manufacturer": "".join(chr(64 + ((manufacturer >> shift) & 31)) for shift in (10, 5, 0)),
        "product_code": int.from_bytes(block[10:12], "little"),
        "display_names": [
            block[pos + 5:pos + 18].decode("ascii").strip()
            for pos in range(54, 126, 18)
            if block[pos:pos + 5] == b"\0\0\0\xfc\0"
        ],
        "extensions": [
            block_check(data, offset + 128 * (index + 1))
            for index in range(block[126])
            if offset + 128 * (index + 2) <= len(data)
        ],
        "extension_count": block[126],
    }


def far_jump(data, offset, assumed_flash_base):
    opcode, ip, cs = struct.unpack_from("<BHH", data, offset)
    if opcode != 0xEA:
        raise ValueError(f"expected a far jump at flash offset {offset:#x}")
    linear = (cs << 4) + ip
    target = linear - assumed_flash_base
    return {
        "flash_offset": offset,
        "hex": data[offset:offset + 5].hex(" "),
        "target_cs_ip": f"{cs:04x}:{ip:04x}",
        "linear_target": linear,
        "target_flash_offset_under_model": target,
        "target_window_start": max(0, target - 8),
        "target_window_hex": data[max(0, target - 8):target + 24].hex(" "),
    }


def main():
    data = pm25ld020_firmware_path().read_bytes()
    artifacts = artifacts_directory()
    survey = json.loads((artifacts / "survey.json").read_text(encoding="utf-8"))

    # The tail jump to 4000:0000 and the startup at file offset zero motivate
    # this model for interpreting near-start code/data references.
    assumed_flash_base = 0x40000
    source_segment = int.from_bytes(data[0x0D:0x0F], "little")
    source_offset = (source_segment << 4) - assumed_flash_base
    report = {
        "edid": [check_edid(data, offset) for offset in survey["magic_offsets"]["EDID base block"]],
        "assumed_flash_base": assumed_flash_base,
        "far_jumps": [far_jump(data, offset, assumed_flash_base) for offset in (0x3FFCF, 0x47)],
        "startup_data_copy": {
            "bytes": data[0x0C:0x20].hex(" "),
            "source_segment": source_segment,
            "source_flash_offset_under_model": source_offset,
            "destination_start": int.from_bytes(data[0x15:0x17], "little"),
            "destination_end_exclusive": int.from_bytes(data[0x18:0x1A], "little"),
            "source_sample_hex": data[source_offset:source_offset + 32].hex(" "),
        },
        "strings": {
            label: [
                match.start() for match in re.finditer(re.escape(label.encode("ascii")), data)
            ]
            for label in ("DellU2414H delay 1500ms", "Dp4320", "Pegasus Splitter App 0.41", "PEGG")
        },
        "tail": {"flash_offset": 0x3FFC0, "hex": data[0x3FFC0:].hex(" ")},
    }
    (artifacts / "candidate_checks.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8",
    )


if __name__ == "__main__":
    main()
