"""Validate and render the opcode 9 handling trace."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from helpers.project.paths import artifacts_directory, repository_root, xtw100_firmware_path


PRIOR_GRAPH = Path(
    "experiments/xtw100_firmware/2026-11-30_152846_usb_irq_call_graph/"
    "artifacts/usb_irq_call_graph.json"
)

FUNCTIONS = {
    "08001f20": ("recv_opcode_dispatcher", "08002091", 356, "opcode switch and case 9 orchestration"),
    "08002ddc": ("FUN_08002ddc", "08002dff", 36, "copy 32-byte request descriptor into firmware state"),
    "08003710": ("FUN_08003710", "08003755", 70, "install serial-flash function table"),
    "080042d4": ("FUN_080042d4", "080042fb", 40, "install serial-memory fallback function table"),
    "08003156": ("FUN_08003156", "080031cb", 118, "initialize first probe GPIO/SPI path and speed"),
    "08003624": ("FUN_08003624", "0800365d", 58, "read and validate three-byte JEDEC-style ID"),
    "080031cc": ("FUN_080031cc", "080031fb", 48, "poll serial-flash status command 0x05"),
    "080031fc": ("FUN_080031fc", "0800323b", 64, "issue serial-flash ID command 0x9f and copy reply bytes"),
    "08003cae": ("FUN_08003cae", "08003da7", 214, "initialize bit-banged two-wire fallback path"),
    "0800422a": ("FUN_0800422a", "080042bf", 150, "detect serial-memory addressing and capacity"),
    "08003da8": ("FUN_08003da8", "08003dcd", 38, "generate two-wire start condition"),
    "08003dce": ("FUN_08003dce", "08003df9", 44, "generate two-wire stop condition"),
    "08003f5a": ("FUN_08003f5a", "08003fa1", 72, "send one two-wire byte and sample acknowledgement"),
    "080040b2": ("FUN_080040b2", "08004229", 360, "test address aliasing while restoring modified bytes"),
}

CASE_9_CALLS = [
    {"site": "08001ff0", "kind": "direct", "target": "08002ddc", "role": "copy descriptor"},
    {"site": "08001ff4", "kind": "direct", "target": "08003710", "role": "install first table"},
    {"site": "08002000", "kind": "table[0]", "target": "08003156", "role": "initialize first path using request[0x10] speed"},
    {"site": "08002008", "kind": "table[3]", "target": "08003624", "role": "first probe"},
    {"site": "0800200c", "kind": "direct", "target": "080042d4", "role": "install fallback table after first probe returns zero"},
    {"site": "08002018", "kind": "table[0]", "target": "08003cae", "role": "initialize fallback path using request[0x10] speed"},
    {"site": "08002020", "kind": "table[3]", "target": "0800422a", "role": "fallback probe"},
]

PATHS = {
    "first_probe": ["08001f20", "08003710", "08003156", "08003624", "080031fc"],
    "first_probe_status_poll": ["08003624", "080031cc"],
    "fallback_probe": ["08001f20", "080042d4", "08003cae", "0800422a", "080040b2"],
}


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def main() -> None:
    firmware = xtw100_firmware_path()
    prior_path = repository_root() / PRIOR_GRAPH
    prior = json.loads(prior_path.read_text(encoding="utf-8"))
    prior_functions = {item["address"]: item for item in prior["functions"]}
    records = []
    for address, (name, body_end, body_size, role) in FUNCTIONS.items():
        old = prior_functions.get(address)
        if old is not None and (old["body_end"] != body_end or old["body_size"] != body_size):
            raise RuntimeError(f"function metadata mismatch at {address}")
        records.append({
            "address": address,
            "name": name,
            "body_start": address,
            "body_end": body_end,
            "body_size": body_size,
            "role": role,
            "role_provenance": "analyst interpretation of captured decompilation and call sites",
            "in_prior_usb_irq_graph": old is not None,
        })

    evidence = {
        "schema_version": 1,
        "source": {
            "path": str(firmware),
            "size_bytes": firmware.stat().st_size,
            "sha256": digest(firmware),
            "architecture": "Arm Cortex-M3 / Thumb-2",
        },
        "target": {"dispatcher": "08001f20", "opcode": 9, "case_range": ["08001fde", "0800203e"]},
        "request_fields": {
            "opcode": "request[1]",
            "descriptor_copy": "request[0:0x20] copied to state at 0x200005d8",
            "speed": "request[0x10], passed to each table[0] initializer",
        },
        "case_9_calls": CASE_9_CALLS,
        "resolved_function_tables": {
            "first": {"installer": "08003710", "slot_0": "08003156", "slot_3": "08003624"},
            "fallback": {"installer": "080042d4", "slot_0": "08003cae", "slot_3": "0800422a"},
        },
        "functions": records,
        "paths": PATHS,
        "response": {
            "first_probe_success": "response[0:3] receives the three ID bytes; response[4] = 1",
            "fallback_probe_success": "response[0:4] receives detected capacity; response[4] = 2",
            "total_failure": "response[4] = 0",
            "response_3": "not assigned by the opcode 9 paths traced here",
        },
        "first_probe": {
            "command": "0x9f",
            "byte_count": 3,
            "reject_values": ["0x000000", "0xffffff"],
            "status_poll_command": "0x05",
        },
        "fallback_probe": {
            "bus_interpretation": "software-driven two-wire/I2C-like signaling",
            "device_address_bytes": ["0xa0", "0xa1", "0xa2", "0xa3"],
            "alias_test_offsets": ["0x2000", "0x8000", "0x10000"],
            "capacity_results": ["0x100", "0x400", "0x2000", "0x8000", "0x10000"],
            "data_preservation": "alias test restores each byte it changes before returning",
        },
        "depth_assessment": {
            "two_layers_sufficient": False,
            "reason": "two layers reach probe wrappers, but the 0x9f transaction and fallback alias test occur deeper",
            "deepest_semantic_path_layers_below_dispatcher": 4,
        },
        "limitations": [
            "Function names other than recv_opcode_dispatcher are Ghidra-generated placeholders.",
            "The two-wire/I2C interpretation is inferred from start/stop signaling, acknowledgement sampling, and address bytes.",
            "The fallback capacity values are firmware return values; mapping them to exact chip families is outside this experiment.",
            "No hardware packet was sent and no target memory was modified during this static analysis.",
        ],
    }

    snapshot = {
        "program": {
            "name": "xtw100编程器固件.bin",
            "language": "ARM:LE:32:Cortex",
            "mapped_range": ["08000000", "0800ffff"],
            "sha256": evidence["source"]["sha256"],
        },
        "dispatcher_case_9": {
            "range": evidence["target"]["case_range"],
            "calls": CASE_9_CALLS,
            "failure_store": {"site": "0800203c", "value": 0, "destination": "response[4]"},
        },
        "function_metadata": records,
        "capture_method": "Ghidra MCP decompilation, disassembly, function metadata, and one-level call queries",
    }

    artifacts = artifacts_directory(create=True)
    (artifacts / "opcode_9_ghidra_snapshot.json").write_text(
        json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (artifacts / "opcode_9_handling.json").write_text(
        json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    lines = [
        "XTW100 opcode 9 handling",
        f"Source SHA-256: {evidence['source']['sha256']}",
        "First probe: serial flash ID command 0x9f; response type 1",
        "Fallback probe: two-wire address/capacity alias test; response type 2",
        "Both probes failed: response type 0",
        "Two call layers sufficient: False",
        "Deepest semantic path below dispatcher: 4 layers",
    ]
    (artifacts / "opcode_9_handling.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
