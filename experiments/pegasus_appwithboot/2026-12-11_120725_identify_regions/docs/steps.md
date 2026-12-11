# Steps

1. On 2026-12-11 JST, the user requested a new experiment in the
   `pegasus_appwithboot` group. Read the experiment and documentation indexes,
   the Turbo186 addressing notes, and the prior PM25LD020 byte survey. The
   open Ghidra program reported a different SHA-256 from the PM25LD020 dump,
   so the flash dump's offsets were treated as comparison evidence only.
2. Tried `uv run --no-project python experiments/create_experiment.py pegasus_appwithboot identify_regions --copy-helper project --source-experiment pm25ld020_firmware/2026-12-10_222401_annotate_debug_printf_formats`.
   The uv interpreter cache write returned access denied. Ran the same
   initializer and arguments with `.venv\Scripts\python.exe` (3.12.14).
   It created this directory and copied the project helper.
3. Recorded the plan and the Ghidra-reported input size and hash. Configured
   the source image in the adjacent project to avoid duplicating the binary.
4. The first `survey_image.py --check` failed during import because the
   copied package still exported the old XTW100 accessor. Updated the package
   export to match the Pegasus accessor before retrying.
5. From the repository root, ran
   `.venv\Scripts\python.exe -B experiments/pegasus_appwithboot/2026-12-11_120725_identify_regions/survey_image.py --check`,
   then ran the same command without `--check`. The input hash matched
   Ghidra. The survey found four exact EDID header hits, three with valid
   checksums. The large FF gap beginning at `0x3B39C` suggested a division
   after the application payload.
6. Queried Ghidra for the memory map, all five pages of function entries
   (250 entries per page except the last), and selected memory and references.
   Checked the listed entries after the application against the raw bytes.
   Three entries fell in uniform FF fill, so used the decoded branch targets
   and startup bytes to identify boot code. The read reference from
   `0x40001E` and startup copy length identify the initialized-data source at
   `0x439100` and explain why some long zero runs are inside that region.
7. Added EDID display-name descriptor decoding and extension tags because
   the boot EDID's name could corroborate which region owns the record.
   Reran the survey with the same command to record those fields.
8. Checked bytes at `0x43DFC0`, `0x43E01E`, and `0x43FFC0`. This
   located the two handoffs and showed that the boot startup has its own
   two-byte initialized-data copy. Saved the Ghidra connector calls and
   responses in `artifacts/ghidra_snapshot.json`. Function-page arguments
   and the exact addresses and lengths are in that snapshot.
9. The user suggested that the area beginning at `0x439100` may extend
   through `0x43A313`. Rechecked the startup copy arithmetic and the bytes
   around `0x43A314`. The copy includes the long zero run and ends at the
   FF boundary, so the results record a single initialized-data span.
10. Loaded both JSON artifacts in PowerShell and checked the principal fill
    boundaries, the EDID names and extension offset, the complete 1,194-entry
    function inventory, the 19 entries in the boot-code region, the
    application copy endpoint, and the tail jump target. Ran
    `survey_image.py` with the same interpreter from the experiment
    directory and verified identical output with `Get-FileHash`. Confirmed
    that Git ignores the configured local INI.
