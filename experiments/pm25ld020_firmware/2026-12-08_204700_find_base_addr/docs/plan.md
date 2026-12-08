# PM25LD020 base-address experiment

## Objective

Derive the runtime mapping between SPI flash offsets and Turbo186 addresses.
Test a flat base of 0x40000 against alternative mappings and report which
parts of the image the evidence supports.

## Inputs and acceptance criteria

- Use the [canonical U7 image](../../../../docs/AI/dell_u2414h/hardware.md#u7)
  through the experiment's filesystem helper. Validate its size and SHA-256.
- Start from the [previous binary analysis](../../2026-12-08_172711_binary_analysis/docs/result_interpretation.md)
  and the existing Ghidra exports. Preserve the exports and notebook.
- Revalidate exported instruction bytes against the raw file before using
  them. Favor a mapping that resolves many independently encoded targets.
  Test the startup jump and data-copy source as additional checks.

## Execution

Use Ghidra MCP read operations to confirm the program and spot-check instruction
boundaries. Use the existing base-zero Ghidra import as a source of file
offsets. From the repository root, run the score_image_bases.py file in this
experiment with the repository .venv Python. Its two CSV inputs are the
existing function and instruction exports in artifacts/. The project helper
uses paths.ini beside paths.example.ini. The script writes base_scores.json
under artifacts/.
