# Identify regions in Pegasus Splitter App 0.41

## Objective

Map populated and fill ranges in the application image and characterize the
two additional 64 KiB memory captures in the open Ghidra program.

## Acceptance criteria

Recover the initialized-data copy from startup, verify EDID checksums, and
look for version strings, handoff trailers, and boot-code evidence. Use
control flow to check byte-based boundaries and identify any uncertain
regions. Keep the capture contents and inferred hardware roles distinct.

## Inputs

| File | CPU base | Bytes | SHA-256 |
| --- | --- | ---: | --- |
| `bin/dell_u2414h/firmware/pm25ld020/PM25LD020_C.bin` | `0x400000` | 262,144 | `3ef10551ba65d2f060e6bd3592276b1510cf98638ff63b5295151072bdc969d6` |
| `bin/dell_u2414h/firmware/pegasus/0000.bin` | `0x000000` | 65,536 | `8e7002788363eec46bf429a384a4864a2b90146f350f1e8ab61c42047d99cf03` |
| `bin/dell_u2414h/firmware/pegasus/FF00.bin` | `0xFF0000` | 65,536 | `ec1d1b270e864a2c51a70ce4898ca3e7992379bf2a7ad48606321ffc855e25c2` |

Ghidra identifies the application as the PM25LD020 flash dump. The user
supplied the two additional ranges as memory extractions. Capture commands
and the monitor's state during acquisition were not supplied.

## Method

1. Adapt the byte survey and copy `helpers/project/` from the
   [AppwithBootCode region experiment](../../../pegasus_appwithboot/2026-12-11_120725_identify_regions/docs/plan.md).
   Use Python 3.12 with its standard library. Copy `paths.example.ini` to
   the adjacent ignored `paths.ini` and run `survey_image.py --check`, then
   `survey_image.py` for the fill, EDID, and trailer survey.
2. Use the Ghidra connector to check the open `/Pegasus Splitter App 0.41`
   program with `x86:LE:16:Turbo186`. Record memory blocks, function entries,
   startup instructions, and targeted raw bytes and references. All queries
   are read-only.
3. Save the Ghidra query arguments and responses in
   `artifacts/ghidra_snapshot.json`. Run `cross_check_regions.py` after
   generating `artifacts/survey.json` to verify the saved observations
   against the captures and write `artifacts/cross_checks.json`. Interpret
   these outputs in `docs/result_interpretation.md`.
