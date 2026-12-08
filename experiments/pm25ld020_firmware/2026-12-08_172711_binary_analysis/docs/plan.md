# PM25LD020 binary analysis plan

## Objective

Map the bytes in the Dell U2414H U7 flash image and identify evidence for a
container, payload, instruction set, or entry point. The STDP4320-family MST
branch device is a candidate consumer of the image. U7's subsystem assignment
is open. [Board notes](../../../../docs/AI/dell_u2414h/stdp4320.md)

## Inputs and environment

- Group and experiment are pm25ld020_firmware and binary_analysis.
- [Canonical image and SHA-256](../../../../docs/AI/dell_u2414h/hardware.md#u7).
  The user reported verifying that two reads had identical SHA-256 hashes.
  This experiment rechecks the canonical file's size and hash.
- Windows and Python 3.12 or newer. Use the configured
  [local Binwalk executable](../../../../docs/AI/project_structure/project_structure.md#canonical-binary-inputs).
  The project helper validates both input hashes.
- Copied and adapted only the filesystem helper from
  [XTW100 opcode 9 probe mechanism](../../xtw100_firmware/2026-11-30_183258_opcode_9_probe_mechanism).
  Copy its adapted example configuration to the adjacent ignored paths.ini.

## Execution and acceptance criteria

1. Run binary_survey.py with the project Python. Validate both inputs and record
   the Binwalk version and default and all-offset signature scans. Keep
   extraction disabled.
2. Calculate Shannon entropy for 1 KiB windows and map long constant-byte
   runs, repeated aligned blocks, common magic bytes, and candidate strings.
   Record byte windows around region boundaries for inspection.
3. Check signature hits for structural agreement. Inspect starts, ends, and
   candidate boundaries for headers, pointers, or reset transfers. Compare
   instruction decodes where bytes or hardware evidence provide plausible
   instruction sets. Require coherent branch targets and startup behavior
   before assigning an entry point. Track flash offsets separately from
   hypothetical CPU addresses.
4. Run check_candidates.py to reproduce the EDID and startup spot checks from
   the survey. Save tool outputs and the structured survey in artifacts/. Document the
   region map, ranked candidates, and reasons for unresolved findings in
   result_interpretation.md.
