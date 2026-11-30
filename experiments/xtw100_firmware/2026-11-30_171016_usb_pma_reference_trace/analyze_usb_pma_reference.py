"""Preserve the XTW100 USB PMA literal search and shallow trace evidence."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from helpers.project.paths import (
    artifacts_directory,
    repository_root,
    xtw100_firmware_path,
)


FLASH_BASE = 0x08000000
MAPPED_FLASH_SIZE = 0x10000
PMA_BASE = 0x40006000
PMA_ENCODING = PMA_BASE.to_bytes(4, "little")
PRIOR_RELATIVE_PATH = Path(
    "experiments/xtw100_firmware/2026-11-30_152846_usb_irq_call_graph/"
    "artifacts/usb_irq_call_graph.json"
)


GHIDRA_FUNCTIONS = {
    "080005ec": {
        "name": "FUN_080005ec",
        "role": "copy USB endpoint RX payload from PMA to ordinary SRAM",
        "interface": "uint(endpoint_address, uint16_t *destination)",
        "pma_literal_load": "08000602",
        "pma_access": "16-bit PMA reads with +4 address stride per payload word",
        "length_source": "endpoint RX descriptor count masked to 10 bits",
        "post_action": "FUN_08000352(endpoint, 0x3000)",
        "direct_callers": [
            "08002734",
            "08002704",
            "080007ee",
            "0800082e",
            "0800085e",
        ],
        "direct_callees": ["08000352"],
    },
    "08000642": {
        "name": "FUN_08000642",
        "role": "copy ordinary SRAM payload to USB endpoint TX buffer in PMA",
        "interface": "int(endpoint_address, const uint16_t *source, int length)",
        "pma_literal_load": "0800065a",
        "pma_access": "32-bit PMA writes with +4 address stride per payload word",
        "length_sink": "endpoint TX descriptor count",
        "post_action": "set endpoint TX status unless already VALID",
        "direct_callers": [
            "08002674",
            "08002704",
            "080007fa",
            "08000850",
        ],
        "direct_callees": ["08000352"],
    },
    "08002704": {
        "name": "FUN_08002704",
        "role": "endpoint 4 OUT receive and command dispatch",
        "flow": [
            "FUN_080005ec(4, SRAM command buffer)",
            "FUN_08001f20(command buffer, response buffer)",
            "if command byte 0 is zero: FUN_08000642(0x85, response, 64)",
        ],
        "direct_callers": ["08000b44"],
        "direct_callees": ["080005ec", "08001f20", "08000642"],
    },
    "08001f20": {
        "name": "FUN_08001f20",
        "role": "application command interpreter",
        "dispatch_field": "byte at command_buffer + 1",
        "observed_cases": [1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12],
        "direct_callers": ["08002704"],
        "note": "Case handlers include direct helpers and unresolved function-table calls.",
    },
    "08002734": {
        "name": "FUN_08002734",
        "role": "endpoint 5 OUT streaming receive path",
        "flow": [
            "FUN_080005ec(5, SRAM stream buffer)",
            "accumulate split packets when configured transfer size exceeds 64 bytes",
            "pass completed chunks to an unresolved function pointer",
        ],
        "direct_callers": ["08000b24", "08000b4e"],
        "direct_callees": ["080005ec"],
    },
    "08000b44": {
        "name": "FUN_08000b44",
        "role": "EP4 callback; delegates to endpoint 4 receive/parse path",
        "direct_callees": ["08002704"],
    },
    "08000b24": {
        "name": "FUN_08000b24",
        "role": "EP2 callback; event 2 receives and event 3 transmits",
        "direct_callees": ["08002734", "08002674"],
    },
    "08000b4e": {
        "name": "FUN_08000b4e",
        "role": "EP5 callback; event 2 receives and event 3 transmits",
        "direct_callees": ["08002734", "08002674"],
    },
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def find_all(data: bytes, needle: bytes) -> list[int]:
    hits: list[int] = []
    start = 0
    while True:
        hit = data.find(needle, start)
        if hit < 0:
            return hits
        hits.append(hit)
        start = hit + 1


def main() -> None:
    firmware = xtw100_firmware_path()
    image = firmware.read_bytes()
    mapped = image[:MAPPED_FLASH_SIZE]
    offsets = find_all(mapped, PMA_ENCODING)

    expected = [0x072C, 0xEE98]
    if offsets != expected:
        raise RuntimeError(
            f"unexpected PMA literal hits: expected {expected!r}, got {offsets!r}"
        )

    prior_path = repository_root() / PRIOR_RELATIVE_PATH
    prior = json.loads(prior_path.read_text(encoding="utf-8"))
    prior_functions = {
        function["address"]: function for function in prior["functions"]
    }

    functions = []
    for address, observation in GHIDRA_FUNCTIONS.items():
        prior_record = prior_functions.get(address)
        functions.append(
            {
                "address": address,
                **observation,
                "in_prior_usb_irq_graph": prior_record is not None,
                "prior_call_depth": (
                    prior_record.get("call_depth") if prior_record else None
                ),
            }
        )

    evidence = {
        "schema_version": 1,
        "source": {
            "path": str(firmware),
            "size_bytes": len(image),
            "sha256": sha256(firmware),
            "mapped_flash": {
                "start": f"0x{FLASH_BASE:08X}",
                "length": MAPPED_FLASH_SIZE,
            },
        },
        "search": {
            "value": f"0x{PMA_BASE:08X}",
            "little_endian_bytes": PMA_ENCODING.hex(" "),
            "literal_hits": [
                {
                    "file_offset": f"0x{offset:05X}",
                    "address": f"{FLASH_BASE + offset:08x}",
                    "classification": (
                        "referenced literal pool entry"
                        if offset == 0x072C
                        else "unreferenced programmed data"
                    ),
                    "ghidra_xrefs": (
                        ["08000602", "0800065a"] if offset == 0x072C else []
                    ),
                }
                for offset in offsets
            ],
        },
        "ghidra": {
            "program_sha256": prior["source"]["sha256"],
            "literal_reference_users": ["080005ec", "08000642"],
            "functions": functions,
        },
        "recovered_paths": {
            "endpoint_4_command": [
                "USB IRQ 080006b6",
                "EP4 callback 08000b44",
                "RX copy 080005ec",
                "endpoint handler 08002704",
                "command interpreter 08001f20",
                "optional TX copy 08000642 to endpoint 0x85",
            ],
            "endpoint_5_stream": [
                "USB IRQ 080006b6",
                "EP5 callback 08000b4e",
                "RX copy 080005ec",
                "stream accumulator 08002734",
                "unresolved configured consumer callback",
            ],
        },
        "prior_experiment": {
            "path": str(PRIOR_RELATIVE_PATH).replace("\\", "/"),
            "root": prior["analysis"]["root"],
            "all_recorded_functions_are_members": all(
                function["in_prior_usb_irq_graph"] for function in functions
            ),
        },
        "limitations": [
            "Ghidra observations were captured from the matching open program and encoded as reviewable experiment evidence; this script does not automate the Ghidra UI.",
            "The unreferenced occurrence at 0x0800EE98 is not treated as a PMA access without corroborating code references.",
            "The endpoint 5 consumer is an unresolved function-pointer call and is not guessed.",
        ],
    }

    artifacts = artifacts_directory(create=True)
    json_path = artifacts / "usb_pma_reference_trace.json"
    text_path = artifacts / "usb_pma_reference_trace.txt"
    json_path.write_text(
        json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    lines = [
        "XTW100 USB PMA reference trace",
        f"Source SHA-256: {evidence['source']['sha256']}",
        "Literal hits: "
        + ", ".join(hit["address"] for hit in evidence["search"]["literal_hits"]),
        "Referenced literal: 0800072c from 08000602 and 0800065a",
        "PMA RX helper: 080005ec",
        "PMA TX helper: 08000642",
        "EP4 parser: 08001f20 (dispatches on command byte 1)",
        "All recorded functions present in prior IRQ graph: "
        + str(evidence["prior_experiment"]["all_recorded_functions_are_members"]),
    ]
    text_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(json_path)
    print(text_path)


if __name__ == "__main__":
    main()
