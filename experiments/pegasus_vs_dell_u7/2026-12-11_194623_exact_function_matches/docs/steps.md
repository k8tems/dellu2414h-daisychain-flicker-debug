# Steps

1. Read the repository experiment conventions, Pegasus region map, Dell
   tail analysis, and Turbo186 address model. From the repository root ran
   the following to create the paired-image experiment and copy the
   in-memory Ghidra helper and schema.

   ~~~powershell
   .venv/Scripts/python.exe -B experiments/create_experiment.py pegasus_vs_dell_u7 exact_function_matches --source-experiment pegasus_appwithboot/2026-12-11_173821_annotate_debug_printf_arguments --copy-helper project --copy-helper ghidra
   ~~~

2. Used `Copy-Item` to replace `helpers/project/paths.py` and its
   `paths.example.ini` with the versions from
   `pegasus_appwithboot/2026-12-11_192912_search_ff00_0063` because that
   helper already validates both canonical inputs. Copied the example
   to the local `paths.ini` and copied the prior local Ghidra/JDK
   settings to `ghidra_projects.ini`. Verified the application startup
   and handoff bytes at file offsets `0`, `3DFC0`, `3E000`, and
   `3FFC0` using a Python stdin snippet. The Dell image had fill at
   the Pegasus boot section locations, so the verified seeds differ by
   image. Both use the same Ghidra analyzer defaults.
3. Ran the extractor and comparison. The first extraction produced 549
   Pegasus and 412 Dell function records. PyGhidra emitted JPype
   property customization warnings on stderr, but extraction exited
   successfully and the raw comparison independently verified the
   body ranges and bytes. A console summary first stopped at a CP932
   encoding error when printing the en dash in the size bands.
   Reprinted the size-band labels with ASCII dashes to inspect the
   counts. There were 25 one-to-one shared hashes and three repeated
   hashes. The 266- and 178-byte matches and low number of repeated
   groups supported building the heatmap despite the modest match rate.
4. Added the heatmap renderer and included the entry region in the
   manifest, then regenerated the comparison and rendered the chart.
   Reviewed raw ranges and first and last bytes for the 266-, 178-,
   28-, and 5-byte groups using a Python snippet piped to
   `.venv/Scripts/python.exe -B -`. Checked that the CSV and plotted
   bins accounted for all 63 matching entries. The spot-check showed
   ordinary far-return boundaries and a repeated 5-byte empty-frame
   stub. It also found one unrelated Pegasus function record at
   `0x43F7DB` with one body byte and zero decoded instructions.
5. Preserved the `0x43F7DB` record and address in the manifest but
   excluded it from the hash comparison. Reran extraction to record
   the updated classification, then regenerated the statistics,
   manifest, groups, and heatmap. The one-byte record had no counterpart
   in the initial run.

## Commands used for extraction and rendering

From the repository root, set the experiment directory in PowerShell and
run the commands in order. The first extraction used `extract_stdout.log`
and `extract_stderr.log`, and the final extraction used the names shown.

~~~powershell
$matchExperiment = 'experiments/pegasus_vs_dell_u7/2026-12-11_194623_exact_function_matches'
.venv/Scripts/python.exe -B "$matchExperiment/extract_functions.py" > "$matchExperiment/artifacts/extract_verified_stdout.log" 2> "$matchExperiment/artifacts/extract_verified_stderr.log"
.venv/Scripts/python.exe -B "$matchExperiment/compare_functions.py"
.venv/Scripts/python.exe -B "$matchExperiment/render_heatmap.py"
~~~

## Follow-up FF00 reference count

1. Confirmed the active Ghidra program with `get_program_info`. Its
   SHA-256 matched the Pegasus input and its base was `0x400000`.
2. Ran a Python stdin snippet with `.venv/Scripts/python.exe -B -` to
   scan the entire Pegasus file for five-byte immediate far calls and
   jumps whose last two bytes encode segment `FF00`. The first byte
   was tested for `9A` or `EA`, and the offset came from the two
   middle bytes in little-endian order. Found 214 raw call candidates
   and no raw jump candidates.
3. Queried `get_xrefs_to` in the read-only Ghidra connector for all
   40 candidate CPU addresses (`0xFF0000 + offset`) with page limit
   200. Each result fit on one page. Matched source and destination
   addresses against the raw encodings. The 213 matches were all
   `UNCONDITIONAL_CALL`. Kept the unmatched candidate at
   `0x421FF4` with a blank reference type in the CSV.
4. Counted calls and distinct targets by application and bootloader
   code range using the addresses in the Pegasus region map. Saved
   the comparison to `artifacts/pegasus_ff00_calls.csv` and added
   the count to the interpretation as a separate point of reference.
