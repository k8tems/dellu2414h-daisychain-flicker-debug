"""Validate and render the opcode-9 probe mechanism trace."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from helpers.project.paths import artifacts_directory, repository_root, xtw100_firmware_path


PRIOR_RESULT = Path(
    "experiments/xtw100_firmware/2026-11-30_180637_analyze_opcode_9_handling/"
    "artifacts/opcode_9_handling.json"
)

FUNCTIONS = {
    "08000b70": ("08000ce7", 368, "configure and enable SPI1 or SPI2"),
    "08000d08": ("08000d25", 30, "blocking SPI byte exchange through SR and DR"),
    "08002704": ("08002733", 48, "EP4 receive, dispatch, and 64-byte response queue"),
    "0800312c": ("08003155", 42, "exchange a byte array through SPI1"),
    "08003156": ("080031cb", 118, "configure first-probe GPIO and SPI1"),
    "080031cc": ("080031fb", 48, "chip-select-framed status command 0x05"),
    "080031fc": ("0800323b", 64, "chip-select-framed identification command 0x9f"),
    "08003624": ("0800365d", 58, "first probe wrapper and ID validation"),
    "08003cae": ("08003da7", 214, "configure fallback GPIO lines"),
    "08003da8": ("08003dcd", 38, "generate two-wire start condition"),
    "08003dce": ("08003df9", 44, "generate two-wire stop condition"),
    "08003dfa": ("08003e6d", 116, "release PA7 and sample acknowledgement"),
    "08003eb8": ("08003f35", 126, "receive one byte by sampling PA7"),
    "08003f36": ("08003f59", 36, "pulse PA5 clock high then low"),
    "08003f5a": ("08003fa1", 72, "transmit one byte on PA7 then sample acknowledgement"),
    "08003fa2": ("08004011", 112, "frame device and memory address bytes"),
    "080040b2": ("08004229", 360, "non-destructive address-alias capacity test"),
    "0800422a": ("080042bf", 150, "fallback probe wrapper"),
}

LITERALS = {
    "08000d28": ("00300140", "SPI1 base 0x40013000"),
    "08000d2c": ("00100240", "RCC base 0x40021000"),
    "08000d30": ("00080140", "GPIOA_CRL 0x40010800"),
    "0800352c": ("00300140", "SPI1 base 0x40013000"),
    "08003538": ("140c0140", "GPIOB_BRR 0x40010c14"),
    "0800353c": ("10080140", "GPIOA_BSRR 0x40010810"),
    "08003d68": ("100c0140", "GPIOB_BSRR 0x40010c10"),
    "08003d80": ("14080140", "GPIOA_BRR 0x40010814"),
    "08004188": ("140c0140", "GPIOB_BRR 0x40010c14"),
    "0800418c": ("14080140", "GPIOA_BRR 0x40010814"),
    "08004190": ("d8000020", "SRAM pointer cell 0x200000d8 used as GPIOA_CRL pointer"),
}

REGISTERS = [
    {"address": "4002100c", "name": "RCC_APB2RSTR", "use": "reset SPI1 before configuration"},
    {"address": "40021018", "name": "RCC_APB2ENR", "use": "enable GPIOA and SPI1 clocks"},
    {"address": "40010800", "name": "GPIOA_CRL", "use": "configure PA2-PA7; SPI1 pins and fallback line direction"},
    {"address": "40010808", "name": "GPIOA_IDR", "use": "sample fallback data/acknowledgement on PA7"},
    {"address": "40010810", "name": "GPIOA_BSRR", "use": "set PA4 chip select and fallback PA5/PA7 high"},
    {"address": "40010814", "name": "GPIOA_BRR", "use": "clear PA4 chip select and fallback PA5/PA7 low"},
    {"address": "40010c10", "name": "GPIOB_BSRR", "use": "set auxiliary GPIOB control lines"},
    {"address": "40010c14", "name": "GPIOB_BRR", "use": "clear auxiliary GPIOB control lines"},
    {"address": "40013000", "name": "SPI1_CR1", "use": "master, software NSS, mode 3, baud divider, enable"},
    {"address": "40013008", "name": "SPI1_SR", "use": "poll TXE bit 1 then RXNE bit 0"},
    {"address": "4001300c", "name": "SPI1_DR", "use": "write transmitted byte and read simultaneously received byte"},
]


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def firmware_bytes(image: bytes, address: str, length: int) -> bytes:
    offset = int(address, 16) - 0x08000000
    return image[offset : offset + length]


def main() -> None:
    firmware = xtw100_firmware_path()
    image = firmware.read_bytes()
    prior_path = repository_root() / PRIOR_RESULT
    prior = json.loads(prior_path.read_text(encoding="utf-8"))
    if prior["target"] != {"dispatcher": "08001f20", "opcode": 9, "case_range": ["08001fde", "0800203e"]}:
        raise RuntimeError("prior opcode-9 target metadata changed")
    if prior["source"]["sha256"] != digest(firmware):
        raise RuntimeError("prior opcode-9 source hash differs")

    literal_records = []
    for address, (expected_hex, interpretation) in LITERALS.items():
        expected = bytes.fromhex(expected_hex)
        observed = firmware_bytes(image, address, len(expected))
        if observed != expected:
            raise RuntimeError(
                f"literal mismatch at {address}: expected {expected.hex()}, got {observed.hex()}"
            )
        literal_records.append({
            "address": address,
            "little_endian_bytes": expected_hex,
            "value": f"{int.from_bytes(expected, 'little'):08x}",
            "interpretation": interpretation,
        })

    function_records = [
        {
            "address": address,
            "body_start": address,
            "body_end": body_end,
            "body_size": body_size,
            "role": role,
            "role_provenance": "analyst interpretation of captured Ghidra evidence",
        }
        for address, (body_end, body_size, role) in FUNCTIONS.items()
    ]

    evidence = {
        "schema_version": 1,
        "source": {
            "path": str(firmware),
            "size_bytes": firmware.stat().st_size,
            "sha256": digest(firmware),
            "architecture": "Arm Cortex-M3 / Thumb-2",
        },
        "scope": "mechanisms below the two opcode-9 probe wrappers",
        "functions": function_records,
        "registers": REGISTERS,
        "first_probe": {
            "mechanism": "STM32 SPI1 hardware in full-duplex master mode",
            "pins": {
                "PA4": "firmware-controlled active-low chip select",
                "PA5": "SPI1 SCK under the default STM32F103 mapping",
                "PA6": "SPI1 MISO under the default STM32F103 mapping",
                "PA7": "SPI1 MOSI under the default STM32F103 mapping",
            },
            "spi_configuration": {
                "CR1_MSTR": 1,
                "CR1_SSM": 1,
                "CR1_SSI": 1,
                "CR1_CPOL": 1,
                "CR1_CPHA": 1,
                "mode": 3,
                "baud_divider_field": "request[0x10], values 0..7 mapped to CR1 BR[2:0]",
                "CR1_SPE": 1,
            },
            "byte_exchange": [
                "poll SPI1_SR.TXE",
                "write one byte to SPI1_DR",
                "poll SPI1_SR.RXNE",
                "read the received byte from SPI1_DR",
            ],
            "status_transaction": {
                "chip_select": "PA4 low before and high after",
                "transfer_bytes": 2,
                "command": "05",
                "result": "bit 0 of received byte 1",
            },
            "identification_transaction": {
                "chip_select": "PA4 low before and high after",
                "transfer_bytes": 4,
                "command": "9f",
                "dummy_transmit_bytes": "three non-semantic stack bytes; only the first transmit byte is deliberately initialized",
                "receive_staging": "four-byte stack-local RX area",
                "result_copy": "received bytes 1..3 copied to response[0..2]",
            },
        },
        "fallback_probe": {
            "mechanism": "software-driven two-wire/I2C-like signaling; no STM32 I2C peripheral access recovered",
            "pins": {
                "PA5": "clock line, mask 0x20",
                "PA7": "bidirectional data line, mask 0x80",
            },
            "line_control": {
                "set_high": "write pin mask to GPIOA_BSRR",
                "set_low": "write pin mask to GPIOA_BRR",
                "sample": "read GPIOA_IDR bit 7",
                "direction": "rewrite PA7 GPIOA_CRL nibble: 0x3 output 50 MHz push-pull, 0x8 input with pull-up/down",
            },
            "start": "clock and data high, data low while clock high, then clock low",
            "stop": "data low, clock high, then data high",
            "transmit_byte": "drive PA7 MSB-first and pulse PA5 once per bit, then release/sample acknowledgement",
            "receive_byte": "place PA7 in input mode, pulse PA5, sample GPIOA_IDR bit 7 MSB-first, restore output mode",
            "address_framing": "compose 0xa0/0xa1-family device bytes with one or two memory-address bytes depending on address width",
            "capacity_test": {
                "candidate_offsets": ["2000", "8000", "10000"],
                "method": "read address 0 and candidate, choose a distinguishing byte, write candidate, reread both locations, then restore the original byte",
                "alias_result": "return candidate offset when address 0 changed with the candidate write; otherwise return zero",
            },
        },
        "buffers": {
            "usb_command_sram": "20000b04",
            "shared_descriptor_sram": "200005d8",
            "function_table_sram": "200005b0",
            "usb_response_sram": "200005f8",
            "spi_transfer_staging": "stack-local TX and RX byte arrays inside status/ID helpers",
            "fallback_staging": "register/local scalar bytes; alias test operates on target memory and restores it",
        },
        "response_propagation": [
            "EP4 receiver copies request PMA to SRAM at 0x20000b04",
            "recv_opcode_dispatcher receives response pointer 0x200005f8",
            "probe wrapper writes ID/capacity and response type into that SRAM buffer",
            "EP4 receiver copies 64 bytes from 0x200005f8 to USB endpoint 0x85 PMA",
        ],
        "answer": {
            "does_firmware_send_0x9f_to_target": True,
            "explanation": "SPI1 hardware shifts command 0x9f on MOSI while PA4 is held low; three further byte times clock the ID response into SPI1_DR",
            "single_probe_peripheral": False,
            "distinction": "first probe uses hardware SPI1; fallback bit-bangs GPIOA PA5/PA7",
        },
        "limitations": [
            "Pin-to-ZIF-socket routing and external level-shifting circuitry are not recoverable from firmware alone.",
            "GPIO port pointer identities are corroborated by direct BSRR/BRR/IDR addresses and register-use patterns; original symbols are absent.",
            "The fallback resembles I2C signaling but drives PA7 push-pull while transmitting, so it is described as I2C-like rather than standards-compliant I2C.",
            "No hardware transaction was performed.",
        ],
    }

    snapshot = {
        "program": {
            "name": "xtw100编程器固件.bin",
            "language": "ARM:LE:32:Cortex",
            "mapped_range": ["08000000", "0800ffff"],
            "sha256": evidence["source"]["sha256"],
        },
        "function_metadata": function_records,
        "validated_literals": literal_records,
        "key_instruction_sites": {
            "spi1_write_dr": "08000d14",
            "spi1_read_dr": "08000d20",
            "status_command_05": "080031dc",
            "id_command_9f": "08003202",
            "id_spi_exchange": "0800321c",
            "id_result_copy_loop": ["0800322a", "08003238"],
            "fallback_sample_pa7": "08003ef4",
            "ep4_dispatch": "08002718",
            "ep85_response_copy": "0800272e",
        },
        "capture_method": "Ghidra MCP decompilation, disassembly, function metadata, calls, xrefs, and memory reads",
    }

    artifacts = artifacts_directory(create=True)
    (artifacts / "probe_mechanism_ghidra_snapshot.json").write_text(
        json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (artifacts / "opcode_9_probe_mechanism.json").write_text(
        json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    lines = [
        "XTW100 opcode 9 probe mechanism",
        f"Source SHA-256: {evidence['source']['sha256']}",
        "First probe: hardware SPI1, mode 3, PA4 active-low chip select",
        "ID transaction: 0x9f plus three clocking bytes; RX bytes 1..3 become response[0..2]",
        "Fallback: GPIO bit-bang on PA5 clock and PA7 data; no I2C peripheral",
        "Buffers: command 0x20000b04, response 0x200005f8, SPI staging on stack",
        "Hardware transaction performed: False",
    ]
    (artifacts / "opcode_9_probe_mechanism.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
