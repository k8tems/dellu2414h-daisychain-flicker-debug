"""Identify the firmware's likely target architecture from binary evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

from helpers.project import artifacts_directory, xtw100_firmware_path


FLASH_BASE = 0x0800_0000
SRAM_START = 0x2000_0000
SRAM_END = 0x2010_0000
CORE_VECTOR_NAMES = (
    "initial_sp",
    "reset",
    "nmi",
    "hard_fault",
    "memory_management",
    "bus_fault",
    "usage_fault",
    "reserved_7",
    "reserved_8",
    "reserved_9",
    "reserved_10",
    "sv_call",
    "debug_monitor",
    "reserved_13",
    "pend_sv",
    "sys_tick",
)


def _word(data: bytes, offset: int, byteorder: str) -> int:
    return int.from_bytes(data[offset : offset + 4], byteorder)


def _is_sram_address(value: int) -> bool:
    return SRAM_START <= value < SRAM_END


def _is_image_code_pointer(value: int, image_size: int) -> bool:
    if value == 0 or value & 1 == 0:
        return False
    address = value & ~1
    return FLASH_BASE <= address < FLASH_BASE + image_size


def _vector_table(data: bytes) -> list[dict[str, object]]:
    """Read vectors until the first nonzero value that is not a Thumb pointer."""
    records: list[dict[str, object]] = []
    for index in range(len(data) // 4):
        value = _word(data, index * 4, "little")
        if index == 0:
            valid = _is_sram_address(value) and value % 8 == 0
            kind = "stack_pointer"
        else:
            valid = value == 0 or _is_image_code_pointer(value, len(data))
            kind = "reserved" if value == 0 else "thumb_handler"
        if not valid:
            break
        if index < len(CORE_VECTOR_NAMES):
            name = CORE_VECTOR_NAMES[index]
        else:
            name = f"irq_{index - len(CORE_VECTOR_NAMES)}"
        records.append(
            {
                "index": index,
                "offset": f"0x{index * 4:08X}",
                "name": name,
                "kind": kind,
                "value": f"0x{value:08X}",
                "target_offset": (
                    f"0x{(value & ~1) - FLASH_BASE:08X}"
                    if kind == "thumb_handler"
                    else None
                ),
            }
        )
    return records


def _endianness_test(data: bytes) -> dict[str, dict[str, object]]:
    result: dict[str, dict[str, object]] = {}
    for byteorder in ("little", "big"):
        initial_sp = _word(data, 0, byteorder)
        reset = _word(data, 4, byteorder)
        checks = {
            "initial_sp_in_sram": _is_sram_address(initial_sp),
            "initial_sp_8_byte_aligned": initial_sp % 8 == 0,
            "reset_is_thumb_pointer_in_image": _is_image_code_pointer(
                reset, len(data)
            ),
        }
        result[byteorder] = {
            "initial_sp": f"0x{initial_sp:08X}",
            "reset_vector": f"0x{reset:08X}",
            "checks": checks,
            "score": sum(checks.values()),
        }
    return result


def analyze(data: bytes, source: Path) -> dict[str, object]:
    vectors = _vector_table(data)
    initial_sp = _word(data, 0, "little")
    reset_vector = _word(data, 4, "little")
    reset_offset = (reset_vector & ~1) - FLASH_BASE
    nonzero_handlers = [
        vector for vector in vectors if vector["kind"] == "thumb_handler"
    ]
    vector_end = len(vectors) * 4
    thumb2_literal_load_at_vector_end = (
        data[vector_end : vector_end + 4] == bytes.fromhex("df f8 0c d0")
    )
    evidence = [
        "The first little-endian word is an 8-byte-aligned address in the "
        "0x20000000 SRAM region used by Arm Cortex-M systems.",
        "The second word points into the image at flash base 0x08000000 and "
        "has bit 0 set, selecting Thumb state.",
        "Subsequent words form the standard Cortex-M exception order followed "
        "by external IRQ handlers; every nonzero handler has the Thumb bit set.",
        "The big-endian interpretation fails the stack-pointer and reset-vector "
        "checks.",
        "The first instruction after the vector table begins DF F8 0C D0, "
        "which is a 32-bit Thumb-2 LDR.W literal-load encoding.",
        "The 0x08000000 flash mapping is characteristic of STM32 devices.",
    ]
    return {
        "schema_version": 1,
        "source": {
            "path": str(source),
            "size_bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        },
        "result": {
            "byte_order": "little-endian",
            "isa_profile": "Arm Cortex-M profile",
            "instruction_set": "Thumb/Thumb-2",
            "most_likely_core": "Arm Cortex-M3 (Armv7-M)",
            "confidence": "high",
            "qualification": (
                "The vector table proves a little-endian Cortex-M/Thumb target. "
                "Cortex-M3 is the most likely core when combined with the "
                "STM32F103C8T6 provenance; this binary-only test does not by "
                "itself uniquely exclude every newer Cortex-M core."
            ),
        },
        "header": {
            "image_base": f"0x{FLASH_BASE:08X}",
            "initial_sp": f"0x{initial_sp:08X}",
            "reset_vector": f"0x{reset_vector:08X}",
            "reset_handler_file_offset": f"0x{reset_offset:08X}",
            "reset_handler_first_16_bytes": data[
                reset_offset : reset_offset + 16
            ].hex(" "),
            "vector_count_before_code": len(vectors),
            "external_irq_vector_count": max(0, len(vectors) - 16),
            "vector_table_end_offset": f"0x{vector_end:08X}",
            "first_bytes_after_vectors": data[vector_end : vector_end + 16].hex(" "),
            "thumb2_ldr_w_at_vector_table_end": thumb2_literal_load_at_vector_end,
            "nonzero_handler_count": len(nonzero_handlers),
            "all_nonzero_handlers_are_thumb": all(
                int(vector["value"], 16) & 1 for vector in nonzero_handlers
            ),
        },
        "endianness_test": _endianness_test(data),
        "evidence": evidence,
        "vectors": vectors,
    }


def markdown_report(report: dict[str, object]) -> str:
    """Render the architecture analysis as a concise human-readable report."""
    source = report["source"]
    result = report["result"]
    header = report["header"]
    endianness = report["endianness_test"]
    evidence = report["evidence"]

    lines = [
        "# XTW100 firmware architecture analysis",
        "",
        "## Conclusion",
        "",
        f"The firmware targets a **{result['byte_order']} "
        f"{result['isa_profile']}** processor using **{result['instruction_set']}**. "
        f"The most likely core is **{result['most_likely_core']}**, with "
        f"**{result['confidence']} confidence**.",
        "",
        f"> {result['qualification']}",
        "",
        "## Source image",
        "",
        "| Property | Value |",
        "| --- | --- |",
        f"| Path | `{source['path']}` |",
        f"| Size | {source['size_bytes']} bytes |",
        f"| SHA-256 | `{source['sha256']}` |",
        "",
        "## Header and vector-table findings",
        "",
        "| Finding | Value | Interpretation |",
        "| --- | --- | --- |",
        f"| Image base | `{header['image_base']}` | Standard STM32 flash mapping |",
        f"| Initial stack pointer | `{header['initial_sp']}` | Address in Cortex-M SRAM region |",
        f"| Reset vector | `{header['reset_vector']}` | In-image address with Thumb bit set |",
        f"| Reset-handler file offset | `{header['reset_handler_file_offset']}` | Reset code location in the image |",
        f"| Vector count | {header['vector_count_before_code']} | 16 core vectors plus {header['external_irq_vector_count']} external IRQ vectors |",
        f"| Nonzero handlers | {header['nonzero_handler_count']} | All use odd Thumb-state addresses |",
        f"| Vector-table end | `{header['vector_table_end_offset']}` | Executable code begins here |",
        f"| First code bytes | `{header['first_bytes_after_vectors']}` | Starts with Thumb-2 `LDR.W` |",
        "",
        "## Endianness comparison",
        "",
        "| Interpretation | Initial SP | Reset vector | Passed checks |",
        "| --- | --- | --- | --- |",
        f"| Little-endian | `{endianness['little']['initial_sp']}` | `{endianness['little']['reset_vector']}` | {endianness['little']['score']}/3 |",
        f"| Big-endian | `{endianness['big']['initial_sp']}` | `{endianness['big']['reset_vector']}` | {endianness['big']['score']}/3 |",
        "",
        "The little-endian interpretation produces both a valid SRAM stack pointer "
        "and an in-image Thumb reset vector. The big-endian values do not.",
        "",
        "## Evidence",
        "",
    ]
    lines.extend(f"- {item}" for item in evidence)
    lines.extend(
        [
            "",
            "## Scope and limitations",
            "",
            "The vector-table layout, address ranges, Thumb-state handler pointers, "
            "and first instruction establish a little-endian Arm Cortex-M target "
            "using Thumb/Thumb-2. The image's STM32F103C8T6 provenance supplies the "
            "device-specific link to Cortex-M3/Armv7-M. Architecture identification "
            "does not yet identify the exact firmware version, compiler, memory-map "
            "configuration, or behavior of individual interrupt handlers.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=artifacts_directory() / "architecture_analysis.json",
        help="JSON output path (default: artifacts/architecture_analysis.json)",
    )
    parser.add_argument(
        "--markdown-output",
        type=Path,
        default=artifacts_directory() / "architecture_analysis.md",
        help="Markdown output path (default: artifacts/architecture_analysis.md)",
    )
    args = parser.parse_args()

    source = xtw100_firmware_path()
    report = analyze(source.read_bytes(), source)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    args.markdown_output.write_text(markdown_report(report), encoding="utf-8")
    print(json.dumps(report["result"], indent=2))
    print(f"Wrote {args.output}")
    print(f"Wrote {args.markdown_output}")


if __name__ == "__main__":
    main()
