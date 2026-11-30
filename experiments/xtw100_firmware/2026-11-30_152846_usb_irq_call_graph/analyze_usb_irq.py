"""Build the XTW100 USB IRQ call-graph and register-reference artifacts."""

from __future__ import annotations

import hashlib
import json
import struct
from collections import deque
from pathlib import Path

from capstone import CS_ARCH_ARM, CS_MODE_THUMB, Cs
from capstone.arm import ARM_OP_IMM, ARM_OP_MEM, ARM_OP_REG, ARM_REG_PC

from helpers.project import artifacts_directory, xtw100_firmware_path


FLASH_BASE = 0x0800_0000
USB_BASE = 0x4000_5C00
USB_PMA_START = 0x4000_6000
USB_PMA_END = 0x4000_6400
SNAPSHOT_PATH = artifacts_directory() / "ghidra_call_graph_snapshot.json"
JSON_OUTPUT = artifacts_directory() / "usb_irq_call_graph.json"
TEXT_OUTPUT = artifacts_directory() / "usb_irq_call_graph.txt"

USB_REGISTERS = {
    **{USB_BASE + 4 * endpoint: f"USB_EP{endpoint}R" for endpoint in range(8)},
    USB_BASE + 0x40: "USB_CNTR",
    USB_BASE + 0x44: "USB_ISTR",
    USB_BASE + 0x48: "USB_FNR",
    USB_BASE + 0x4C: "USB_DADDR",
    USB_BASE + 0x50: "USB_BTABLE",
}

LABEL_PROVENANCE = {
    "stm32_rm0008": [
        "USB_ISTR", "USB_CNTR", "USB_EPnR", "RESET", "SUSP", "WKUP",
        "ESOF", "CTR", "CTR_RX", "CTR_TX", "SETUP register bit",
    ],
    "usb_specification": [
        "endpoint", "control endpoint", "SETUP transaction", "IN transaction",
        "OUT transaction",
    ],
    "observed_firmware_constants": ["callback event code 1", "callback event code 2", "callback event code 3"],
    "analyst_inference": [
        "1 = SETUP", "2 = OUT/RX", "3 = IN/TX", "semantic function names",
    ],
    "ghidra_generated": ["FUN_*", "DAT_*", "LAB_*"],
    "note": (
        "The firmware contains no original symbols. Addresses and numeric constants are observed; "
        "semantic function names and callback descriptions are analyst-created."
    ),
}

# Ghidra did not define the vector target as a function because the vector table
# had not been typed. Its body has two code ranges separated by a literal pool.
HANDLER = {
    "name": "USB_LP_CAN_RX0_handler",
    "address": "080006b6",
    "body_start": "080006b6",
    "body_end": "080007c3",
    "body_ranges": [
        {"start": "080006b6", "end": "08000717"},
        {"start": "08000730", "end": "080007c3"},
    ],
    "body_size": 246,
    "size_basis": "sum of reachable instruction bytes; literal pools excluded",
    "ghidra_signature": None,
    "interface": {
        "prototype": "void USB_LP_CAN_RX0_handler(void)",
        "abi": "Arm Cortex-M exception entry/return",
        "parameters": [],
        "return": "exception return via pop {..., pc}",
        "confidence": "high",
    },
}

# These callback table entries are valid Thumb entry points but were not
# independently defined as functions by Ghidra. Each is a two-byte `bx lr`.
CALLBACK_STUBS = {
    "08000b22": "endpoint_1_noop_callback",
    "08000b42": "endpoint_3_noop_callback",
    "08000b6c": "endpoint_6_noop_callback",
}

INFERRED_INTERFACES = {
    "08000426": "void usb_reset_reinitialize(void)",
    "08000b14": "void usb_reset_hook(void)",
    "08000488": "void usb_enter_suspend(void)",
    "08000b1c": "void usb_suspend_hook(void)",
    "080004a6": "void usb_leave_suspend(void)",
    "08000b1e": "void usb_wakeup_hook(void)",
    "080007cc": "void reset_usb_software_state(void)",
    "0800086a": "void endpoint_0_callback(uint32_t event_code)",
    "08000b22": "void endpoint_1_noop_callback(uint32_t event_code)",
    "08000b24": "void endpoint_2_callback(uint32_t event_code)",
    "08000b42": "void endpoint_3_noop_callback(uint32_t event_code)",
    "08000b44": "void endpoint_4_callback(uint32_t event_code)",
    "08000b4e": "void endpoint_5_callback(uint32_t event_code)",
    "08000b6c": "void endpoint_6_noop_callback(uint32_t event_code)",
}

HANDLER_DIRECT_CALLS = [
    {"call_site": "080006c4", "target": "08000426", "kind": "direct", "condition": "USB_ISTR.RESET", "condition_label_source": "STM32 RM0008"},
    {"call_site": "080006c8", "target": "08000b14", "kind": "direct", "condition": "USB_ISTR.RESET", "condition_label_source": "STM32 RM0008"},
    {"call_site": "080006dc", "target": "08000488", "kind": "direct", "condition": "USB_ISTR.SUSP", "condition_label_source": "STM32 RM0008"},
    {"call_site": "080006e0", "target": "08000b1c", "kind": "direct", "condition": "USB_ISTR.SUSP", "condition_label_source": "STM32 RM0008"},
    {"call_site": "080006f4", "target": "080004a6", "kind": "direct", "condition": "USB_ISTR.WKUP", "condition_label_source": "STM32 RM0008"},
    {"call_site": "080006f8", "target": "08000b1e", "kind": "direct", "condition": "USB_ISTR.WKUP", "condition_label_source": "STM32 RM0008"},
]

CALLBACK_CALL_SITES = {
    1: {"site": "0800077a", "event": "SETUP (CTR_RX with SETUP set)"},
    2: {"site": "08000786", "event": "OUT/RX (CTR_RX without SETUP)"},
    3: {"site": "080007b4", "event": "IN/TX (CTR_TX)"},
}


def _address(value: str | int) -> int:
    return value if isinstance(value, int) else int(value, 16)


def _ranges(record: dict) -> list[tuple[int, int]]:
    if "body_ranges" in record:
        return [(_address(item["start"]), _address(item["end"]) + 1) for item in record["body_ranges"]]
    return [(_address(record["body_start"]), _address(record["body_end"]) + 1)]


def _read_u32(image: bytes, address: int) -> int | None:
    offset = address - FLASH_BASE
    if offset < 0 or offset + 4 > len(image):
        return None
    return struct.unpack_from("<I", image, offset)[0]


def _access_type(mnemonic: str) -> str:
    if mnemonic.startswith("ldr"):
        return "read"
    if mnemonic.startswith("str"):
        return "write"
    return "unknown"


def find_usb_references(image: bytes, record: dict) -> list[dict]:
    """Use lightweight constant propagation to recover absolute USB accesses."""
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    md.detail = True
    references: list[dict] = []
    seen: set[tuple[int, str, str]] = set()

    for start, end in _ranges(record):
        constants: dict[int, int] = {}
        endpoint_bases: set[int] = set()
        code = image[start - FLASH_BASE : end - FLASH_BASE]
        for instruction in md.disasm(code, start):
            operands = instruction.operands

            # Record memory accesses using a previously recovered absolute base.
            for operand in operands:
                if operand.type != ARM_OP_MEM or operand.mem.base == ARM_REG_PC:
                    continue
                if operand.mem.base in endpoint_bases and operand.mem.base not in constants:
                    register = "USB_EPnR"
                    key = (instruction.address, register, _access_type(instruction.mnemonic))
                    target = USB_BASE
                    dynamic_index = True
                elif operand.mem.base not in constants:
                    continue
                else:
                    target = constants[operand.mem.base] + operand.mem.disp
                    dynamic_index = operand.mem.index != 0
                if operand.mem.base in endpoint_bases and operand.mem.base not in constants:
                    pass
                elif target in USB_REGISTERS and not dynamic_index:
                    register = USB_REGISTERS[target]
                    key = (instruction.address, register, _access_type(instruction.mnemonic))
                elif USB_BASE <= target < USB_BASE + 0x20 and dynamic_index:
                    register = "USB_EPnR"
                    key = (instruction.address, register, _access_type(instruction.mnemonic))
                elif USB_PMA_START <= target < USB_PMA_END:
                    register = "USB_PMA"
                    key = (instruction.address, register, _access_type(instruction.mnemonic))
                else:
                    continue
                if key not in seen:
                    seen.add(key)
                    references.append(
                        {
                            "instruction": f"{instruction.address:08x}",
                            "register": register,
                            "address": (f"0x{target:08X}" if register != "USB_EPnR" else "0x40005C00 + 4*n"),
                            "access": key[2],
                            "instruction_text": f"{instruction.mnemonic} {instruction.op_str}".strip(),
                        }
                    )

            old_constants = dict(constants)
            old_endpoint_bases = set(endpoint_bases)
            try:
                _, writes = instruction.regs_access()
            except Exception:
                writes = []
            for register in writes:
                constants.pop(register, None)
                endpoint_bases.discard(register)

            # PC-relative literal load.
            if (
                instruction.mnemonic.startswith("ldr")
                and len(operands) >= 2
                and operands[0].type == ARM_OP_REG
                and operands[1].type == ARM_OP_MEM
                and operands[1].mem.base == ARM_REG_PC
            ):
                literal_address = ((instruction.address + 4) & ~3) + operands[1].mem.disp
                value = _read_u32(image, literal_address)
                if value is not None:
                    constants[operands[0].reg] = value
                    if value == USB_BASE:
                        endpoint_bases.add(operands[0].reg)
                continue

            # Preserve common constant-building and pointer-adjustment forms.
            if operands and operands[0].type == ARM_OP_REG:
                destination = operands[0].reg
                if instruction.mnemonic.startswith("mov") and len(operands) >= 2:
                    if operands[1].type == ARM_OP_IMM:
                        constants[destination] = operands[1].imm & 0xFFFFFFFF
                    elif operands[1].type == ARM_OP_REG and operands[1].reg in old_constants:
                        constants[destination] = old_constants[operands[1].reg]
                    if operands[1].type == ARM_OP_REG and operands[1].reg in old_endpoint_bases:
                        endpoint_bases.add(destination)
                elif instruction.mnemonic.startswith(("add", "sub")) and len(operands) >= 2:
                    sign = -1 if instruction.mnemonic.startswith("sub") else 1
                    if len(operands) == 2 and operands[1].type == ARM_OP_IMM and destination in old_constants:
                        constants[destination] = (old_constants[destination] + sign * operands[1].imm) & 0xFFFFFFFF
                    elif (
                        len(operands) >= 3
                        and operands[1].type == ARM_OP_REG
                        and operands[1].reg in old_constants
                        and operands[2].type == ARM_OP_IMM
                    ):
                        constants[destination] = (old_constants[operands[1].reg] + sign * operands[2].imm) & 0xFFFFFFFF
                    if constants.get(destination) == USB_BASE:
                        endpoint_bases.add(destination)
                elif instruction.mnemonic.startswith("mla") and len(operands) >= 4:
                    if operands[3].type == ARM_OP_REG and operands[3].reg in old_endpoint_bases:
                        endpoint_bases.add(destination)

            # ADD.W base, base, index, LSL #2 is another common EPnR address form.
            if instruction.mnemonic.startswith("add") and len(operands) >= 3:
                if operands[1].type == ARM_OP_REG and operands[1].reg in old_endpoint_bases:
                    endpoint_bases.add(operands[0].reg)

    return references


def endpoint_callback_table(image: bytes) -> list[dict]:
    table_address = 0x0800_3098
    offset = table_address - FLASH_BASE
    values = struct.unpack_from("<8I", image, offset)
    result = []
    for endpoint, value in enumerate(values):
        result.append(
            {
                "endpoint": endpoint,
                "stored_value": f"0x{value:08X}",
                "target": f"{value & ~1:08x}" if value else None,
                "thumb_bit_set": bool(value & 1),
            }
        )
    return result


def main() -> None:
    firmware_path = xtw100_firmware_path()
    image = firmware_path.read_bytes()
    digest = hashlib.sha256(image).hexdigest()
    snapshot = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    if digest != snapshot["source"]["sha256"]:
        raise ValueError("firmware hash does not match the Ghidra snapshot")

    functions = {address: dict(record) for address, record in snapshot["functions"].items()}
    functions[HANDLER["address"]] = dict(HANDLER)
    for address, name in CALLBACK_STUBS.items():
        functions[address] = {
            "name": name,
            "address": address,
            "body_start": address,
            "body_end": f"{int(address, 16) + 1:08x}",
            "body_size": 2,
            "size_basis": "single Thumb bx lr instruction",
            "ghidra_signature": None,
        }

    for address, record in functions.items():
        inferred = INFERRED_INTERFACES.get(address)
        record["interface"] = record.get("interface") or {
            "prototype": inferred,
            "ghidra_signature": record.get("signature"),
            "status": "inferred" if inferred else "not_recovered",
            "confidence": "high" if inferred else "unknown",
            "note": (
                "Inferred from call sites and decompiler data flow."
                if inferred
                else "The Ghidra auto-signature is retained, but parameters and return type were not recovered."
            ),
        }
        record["usb_register_references"] = find_usb_references(image, record)

    callbacks = endpoint_callback_table(image)
    handler_calls = list(HANDLER_DIRECT_CALLS)
    for callback in callbacks:
        if callback["target"] is None:
            continue
        for event_code, event in CALLBACK_CALL_SITES.items():
            handler_calls.append(
                {
                    "call_site": event["site"],
                    "target": callback["target"],
                    "kind": "resolved_indirect_callback",
                    "condition": (
                        f"endpoint={callback['endpoint']}, event_code={event_code}, "
                        f"event={event['event']}"
                    ),
                    "event_code_source": "observed firmware constant",
                    "event_label_source": "analyst inference from STM32 RM0008 flags at the call site",
                }
            )

    calls: dict[str, list[dict]] = {
        address: [dict(item) for item in items]
        for address, items in snapshot["calls"].items()
    }
    calls[HANDLER["address"]] = handler_calls
    for address in CALLBACK_STUBS:
        calls[address] = []

    # Compute minimum call depth while retaining unresolved computed calls.
    depths = {HANDLER["address"]: 0}
    queue = deque([HANDLER["address"]])
    while queue:
        caller = queue.popleft()
        for edge in calls.get(caller, []):
            target = edge.get("target")
            if not target or target not in functions:
                continue
            depth = depths[caller] + 1
            if target not in depths or depth < depths[target]:
                depths[target] = depth
                queue.append(target)

    ordered_functions = []
    for address in sorted(functions, key=lambda item: (depths.get(item, 999), int(item, 16))):
        record = functions[address]
        record["call_depth"] = depths.get(address)
        record["calls"] = calls.get(address, [])
        ordered_functions.append(record)

    all_references = [
        {"function": record["address"], **reference}
        for record in ordered_functions
        for reference in record["usb_register_references"]
    ]
    unresolved = [
        {"caller": caller, **edge}
        for caller, edges in calls.items()
        for edge in edges
        if not edge.get("direct", edge.get("kind") != "computed") and edge.get("target") is None
    ]
    report = {
        "schema_version": 1,
        "source": {
            "path": str(firmware_path),
            "size_bytes": len(image),
            "sha256": digest,
            "architecture": "Arm Cortex-M3 / Thumb-2",
        },
        "analysis": {
            "root": HANDLER["address"],
            "function_count": len(ordered_functions),
            "reachable_function_count": sum(item["call_depth"] is not None for item in ordered_functions),
            "scope": "transitive closure of Ghidra direct calls plus statically resolved endpoint callbacks",
            "function_metadata_source": "artifacts/ghidra_call_graph_snapshot.json",
            "register_reference_method": "Capstone disassembly with lightweight PC-relative constant propagation",
            "label_provenance": LABEL_PROVENANCE,
            "limitations": [
                "Unresolved register-indirect calls below the endpoint callback layer remain explicit and are not guessed.",
                "Interfaces without an inferred prototype retain Ghidra's auto-signature and are marked not_recovered.",
                "Constant propagation is intentionally conservative and may omit addresses formed through complex arithmetic.",
            ],
        },
        "endpoint_callback_table": callbacks,
        "usb_register_references": all_references,
        "unresolved_indirect_calls": unresolved,
        "functions": ordered_functions,
    }
    JSON_OUTPUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "XTW100 USB IRQ call graph",
        "===========================",
        f"Root: 0x{HANDLER['address'].upper()}",
        f"Reachable functions: {report['analysis']['reachable_function_count']}",
        f"Unresolved indirect calls: {len(unresolved)}",
        "",
        "Functions",
        "---------",
    ]
    for record in ordered_functions:
        if record["call_depth"] is None:
            continue
        prototype = record["interface"].get("prototype") or record["interface"].get("ghidra_signature")
        registers = sorted({item["register"] for item in record["usb_register_references"]})
        lines.append(
            f"depth={record['call_depth']:>2} 0x{record['address'].upper()} "
            f"size={record['body_size']:>4} {prototype or record['name']} "
            f"USB={','.join(registers) if registers else '-'}"
        )
    lines.extend(["", "Endpoint callbacks", "------------------"])
    for callback in callbacks:
        lines.append(f"EP{callback['endpoint']}: {callback['target'] or 'NULL'}")
    lines.extend(["", "USB register accesses", "---------------------"])
    for reference in all_references:
        lines.append(
            f"0x{reference['instruction'].upper()} {reference['access']:<5} "
            f"{reference['register']:<11} in 0x{reference['function'].upper()}"
        )
    TEXT_OUTPUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {JSON_OUTPUT}")
    print(f"Wrote {TEXT_OUTPUT}")


if __name__ == "__main__":
    main()
