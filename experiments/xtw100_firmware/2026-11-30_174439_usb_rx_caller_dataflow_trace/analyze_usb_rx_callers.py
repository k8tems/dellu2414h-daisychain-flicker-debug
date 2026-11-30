"""Validate and render the shallow USB RX caller/data-flow trace."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from helpers.project.paths import (
    artifacts_directory,
    repository_root,
    xtw100_firmware_path,
)


PRIOR_GRAPH = Path(
    "experiments/xtw100_firmware/2026-11-30_152846_usb_irq_call_graph/"
    "artifacts/usb_irq_call_graph.json"
)
PRIOR_PMA = Path(
    "experiments/xtw100_firmware/2026-11-30_171016_usb_pma_reference_trace/"
    "artifacts/usb_pma_reference_trace.json"
)


CALL_SITES = [
    {
        "address": "08002742",
        "caller": "08002734",
        "endpoint_argument": "0x05",
        "destination": "DAT_080027dc",
        "return_use": "initializes accumulated byte count",
    },
    {
        "address": "08002786",
        "caller": "08002734",
        "endpoint_argument": "0x05",
        "destination": "DAT_080027dc + accumulated_byte_count",
        "return_use": "advances accumulated byte count",
    },
    {
        "address": "0800270c",
        "caller": "08002704",
        "endpoint_argument": "0x04",
        "destination": "DAT_080027d8",
        "return_use": "nonzero length gates command parsing",
    },
    {
        "address": "080007f4",
        "caller": "080007ee",
        "endpoint_argument": "0x00",
        "destination": "DAT_08000b00",
        "return_use": "ignored",
    },
    {
        "address": "08000836",
        "caller": "0800082e",
        "endpoint_argument": "0x00",
        "destination": "*DAT_08000b04 (current control-data pointer)",
        "return_use": "advances pointer and reduces remaining length",
    },
    {
        "address": "08000864",
        "caller": "0800085e",
        "endpoint_argument": "0x00",
        "destination": "DAT_08000b08",
        "return_use": "ignored",
    },
]


FUNCTIONS = {
    "080005ec": {
        "name": "usb_copy_rx_pma_to_sram",
        "body_start": "080005ec",
        "body_end": "08000641",
        "body_size": 86,
        "interface": "uint32_t usb_copy_rx_pma_to_sram(uint32_t endpoint_address, uint16_t *destination)",
        "interface_confidence": "high",
        "role": "copy endpoint RX payload from USB PMA to SRAM and return byte count",
        "direct_callers": ["08002734", "08002704", "080007ee", "0800082e", "0800085e"],
        "direct_callees": ["08000352"],
    },
    "08002734": {
        "name": "FUN_08002734",
        "body_start": "08002734",
        "body_end": "080027c3",
        "body_size": 144,
        "interface": "void FUN_08002734(void)",
        "interface_confidence": "high",
        "role": "endpoint 5 stream receive and accumulation",
        "direct_callers": ["08000b24", "08000b4e"],
        "direct_callees": ["080005ec", None],
        "buffer_flow": "accumulate DAT_080027dc, then pass buffer to *(DAT_080027c8 + 0x14)",
        "terminal_consumer": "unresolved configured function pointer",
    },
    "08002704": {
        "name": "FUN_08002704",
        "body_start": "08002704",
        "body_end": "08002733",
        "body_size": 48,
        "interface": "void FUN_08002704(void)",
        "interface_confidence": "high",
        "role": "endpoint 4 command receive, dispatch, and optional response",
        "direct_callers": ["08000b44"],
        "direct_callees": ["080005ec", "08001f20", "08000642"],
        "buffer_flow": "pass DAT_080027d8 directly to FUN_08001f20",
        "terminal_consumer": "application command parser at 0x08001F20",
    },
    "080007ee": {
        "name": "FUN_080007ee",
        "body_start": "080007ee",
        "body_end": "080007f9",
        "body_size": 12,
        "interface": "void FUN_080007ee(void)",
        "interface_confidence": "high",
        "role": "copy endpoint 0 SETUP payload into setup buffer",
        "direct_callers": ["0800086a"],
        "direct_callees": ["080005ec"],
        "buffer_flow": "FUN_0800086a immediately parses DAT_08000b00 as an 8-byte USB setup request",
        "terminal_consumer": "endpoint 0 control-request parser at 0x0800086A",
    },
    "0800082e": {
        "name": "FUN_0800082e",
        "body_start": "0800082e",
        "body_end": "0800084f",
        "body_size": 34,
        "interface": "void FUN_0800082e(void)",
        "interface_confidence": "high",
        "role": "receive endpoint 0 OUT data stage into configured target buffer",
        "direct_callers": ["0800086a"],
        "direct_callees": ["080005ec"],
        "buffer_flow": "advance configured buffer pointer and decrement remaining control-data length",
        "terminal_consumer": "request-specific buffer configured during endpoint 0 SETUP handling",
    },
    "0800085e": {
        "name": "FUN_0800085e",
        "body_start": "0800085e",
        "body_end": "08000869",
        "body_size": 12,
        "interface": "void FUN_0800085e(void)",
        "interface_confidence": "high",
        "role": "receive endpoint 0 payload into fixed auxiliary/status buffer",
        "direct_callers": ["0800086a"],
        "direct_callees": ["080005ec"],
        "buffer_flow": "copy into DAT_08000b08; no subsequent parse recovered in this shallow scope",
        "terminal_consumer": "likely endpoint 0 status-stage sink",
        "role_confidence": "medium",
    },
    "08000b24": {
        "name": "FUN_08000b24",
        "body_start": "08000b24",
        "body_end": "08000b41",
        "body_size": 30,
        "interface": "void FUN_08000b24(int event_code)",
        "interface_confidence": "high",
        "role": "endpoint 2 callback table entry sharing the stream handlers",
        "direct_callers": [],
        "direct_callees": ["08002734", "08002674"],
        "note": "Event 2 selects RX and event 3 selects TX completion; RX helper itself explicitly reads endpoint 5.",
    },
    "08000b4e": {
        "name": "usb_ep5_stream_callback",
        "body_start": "08000b4e",
        "body_end": "08000b6b",
        "body_size": 30,
        "interface": "void usb_ep5_stream_callback(int event_code)",
        "interface_confidence": "high",
        "role": "endpoint 5 callback; event 2 receives and event 3 continues transmission",
        "direct_callers": [],
        "direct_callees": ["08002734", "08002674"],
    },
    "08000b44": {
        "name": "usb_ep4_command_callback",
        "body_start": "08000b44",
        "body_end": "08000b4d",
        "body_size": 10,
        "interface": "void usb_ep4_command_callback(int event_code)",
        "interface_confidence": "medium",
        "role": "endpoint 4 callback that unconditionally delegates to command receive",
        "direct_callers": [],
        "direct_callees": ["08002704"],
    },
    "0800086a": {
        "name": "FUN_0800086a",
        "body_start": "0800086a",
        "body_end": "08000ae7",
        "body_size": 618,
        "interface": "void FUN_0800086a(int event_code)",
        "interface_confidence": "high",
        "role": "endpoint 0 control-transfer state machine and setup-request parser",
        "direct_callers": [],
        "direct_callees_of_interest": ["080007ee", "0800082e", "0800085e"],
        "parser_evidence": "on event 1, parses bmRequestType, bRequest, wValue, wIndex, and wLength fields from DAT_08000b00",
    },
    "08001f20": {
        "name": "FUN_08001f20",
        "body_start": "08001f20",
        "body_end": "08002091",
        "body_size": 356,
        "interface": "void FUN_08001f20(uint8_t *command, uint8_t *response, ...)",
        "interface_confidence": "medium",
        "role": "XTW100 application command parser",
        "direct_callers": ["08002704"],
        "dispatch_field": "command[1]",
        "observed_cases": [1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12],
        "note": "The only observed caller explicitly supplies command and response pointers; Ghidra also models live r2/r3 values in one case.",
    },
}


PATHS = {
    "endpoint_0_setup": [
        "080006b6 USB IRQ",
        "0800086a endpoint 0 callback event 1",
        "080007ee setup copy",
        "080005ec PMA-to-SRAM copy",
        "0800086a parses standard USB setup fields",
    ],
    "endpoint_0_out_data": [
        "080006b6 USB IRQ",
        "0800086a endpoint 0 callback event 2",
        "0800082e data-stage copy",
        "080005ec PMA-to-SRAM copy",
        "request-specific configured target buffer",
    ],
    "endpoint_4_command": [
        "080006b6 USB IRQ",
        "08000b44 endpoint 4 callback",
        "08002704 command receive",
        "080005ec PMA-to-SRAM copy",
        "08001f20 application parser dispatches on command[1]",
    ],
    "endpoint_5_stream": [
        "080006b6 USB IRQ",
        "08000b4e endpoint 5 callback event 2",
        "08002734 stream accumulator",
        "080005ec PMA-to-SRAM copy",
        "unresolved configured stream consumer",
    ],
}


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def main() -> None:
    firmware = xtw100_firmware_path()
    root = repository_root()
    prior_graph_path = root / PRIOR_GRAPH
    prior_pma_path = root / PRIOR_PMA
    prior_graph = json.loads(prior_graph_path.read_text(encoding="utf-8"))
    prior_pma = json.loads(prior_pma_path.read_text(encoding="utf-8"))

    prior_functions = {
        item["address"]: item for item in prior_graph["functions"]
    }
    missing = sorted(set(FUNCTIONS) - set(prior_functions))
    if missing:
        raise RuntimeError(f"functions absent from prior USB IRQ graph: {missing}")
    if prior_pma["ghidra"]["literal_reference_users"] != ["080005ec", "08000642"]:
        raise RuntimeError("prior PMA experiment has unexpected literal users")

    callback_targets = {
        item["endpoint"]: item["target"]
        for item in prior_graph["endpoint_callback_table"]
    }
    expected_callbacks = {0: "0800086a", 2: "08000b24", 4: "08000b44", 5: "08000b4e"}
    for endpoint, target in expected_callbacks.items():
        if callback_targets.get(endpoint) != target:
            raise RuntimeError(
                f"endpoint {endpoint} callback mismatch: expected {target}, got {callback_targets.get(endpoint)}"
            )

    function_records = []
    for address, record in FUNCTIONS.items():
        previous = prior_functions[address]
        function_records.append(
            {
                "address": address,
                **record,
                "in_prior_usb_irq_graph": True,
                "prior_call_depth": previous.get("call_depth"),
            }
        )

    evidence = {
        "schema_version": 1,
        "source": {
            "path": str(firmware),
            "size_bytes": firmware.stat().st_size,
            "sha256": digest(firmware),
            "architecture": "Arm Cortex-M3 / Thumb-2",
        },
        "target": {
            "address": "080005ec",
            "name": "usb_copy_rx_pma_to_sram",
            "direct_call_site_count": len(CALL_SITES),
            "distinct_direct_caller_count": len({item["caller"] for item in CALL_SITES}),
        },
        "call_sites": CALL_SITES,
        "functions": function_records,
        "receive_paths": PATHS,
        "interpretation_summary": {
            "application_parser": "08001f20",
            "application_parser_dispatch_field": "command[1]",
            "usb_control_parser": "0800086a",
            "stream_consumer": "unresolved function pointer at *(DAT_080027c8 + 0x14)",
            "independent_application_parser_per_copy_caller": False,
        },
        "prior_graph": {
            "path": str(PRIOR_GRAPH).replace("\\", "/"),
            "root": prior_graph["analysis"]["root"],
            "all_traced_functions_present": True,
            "callback_targets_verified": expected_callbacks,
        },
        "limitations": [
            "The endpoint 5 stream consumer remains an unresolved function pointer.",
            "The endpoint 0 fixed-buffer helper at 0x0800085E is interpreted as a likely status-stage sink with medium confidence.",
            "Interfaces are inferred from decompiler output and call sites; original symbols and prototypes are absent.",
            "The experiment preserves captured Ghidra observations but does not automate the Ghidra UI.",
        ],
    }

    artifacts = artifacts_directory(create=True)
    json_path = artifacts / "usb_rx_caller_dataflow_trace.json"
    text_path = artifacts / "usb_rx_caller_dataflow_trace.txt"
    json_path.write_text(
        json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    lines = [
        "XTW100 USB RX caller/data-flow trace",
        f"Source SHA-256: {evidence['source']['sha256']}",
        "Direct call sites: 6",
        "Distinct callers: 5",
        "Application parser: 08001f20 (dispatches on command[1])",
        "USB control parser: 0800086a",
        "Stream consumer: unresolved configured function pointer",
        "All traced functions present in prior IRQ graph: True",
    ]
    text_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json_path)
    print(text_path)


if __name__ == "__main__":
    main()
