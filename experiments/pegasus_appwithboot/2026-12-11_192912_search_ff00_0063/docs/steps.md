# Steps

1. Read the project and experiment layout guides, the Turbo186 addressing
   and FF00 notes, and the Pegasus section map. Initialized the experiment
   under the existing `pegasus_appwithboot` group because the Pegasus
   bootloader's format-string call is the anchor. Dell U7 was included
   as a comparison input. From the repository root, ran
   `.venv/Scripts/python.exe -B experiments/create_experiment.py pegasus_appwithboot search_ff00_0063 --copy-helper project`.
2. Wrote the hypothesis directly into `plan.md`. Copied the project
   helper from the previous Pegasus experiment, added the Dell path and
   hash, and pointed both input keys at the local canonical images.
   Ran `Copy-Item -LiteralPath 'experiments/pegasus_appwithboot/2026-12-11_192912_search_ff00_0063/helpers/project/config/paths.example.ini' -Destination 'experiments/pegasus_appwithboot/2026-12-11_192912_search_ff00_0063/helpers/project/config/paths.ini'`.
3. Ran `.venv/Scripts/python.exe -B experiments/pegasus_appwithboot/2026-12-11_192912_search_ff00_0063/search_table.py`.
   The script validated both input images and wrote `artifacts/search.json`.
   Scored the 18 low offsets, first with `E9` only and then with
   `EB` plus one of `00`, `90`, `CC`, or `FF` also allowed.
   Scored candidates with and without the `0063` slot separately so
   clusters of ordinary jumps could be compared with the anchored hits.
4. Read the JSON in a Python snippet piped to
   `.venv/Scripts/python.exe -B -`. Printed the raw call counts,
   per-mode histograms, and the three strongest candidates per group.
   Neither image exceeded four matched slots with the anchor. The
   stronger unanchored candidates prompted a comparison of their
   decoded destinations and a check of the anchored Pegasus hits
   against the prior function review CSV.
5. In a second Python snippet run with the same command, called
   `search()` on a 512-byte synthetic buffer. Planted
   `E9 00 00` at every scored slot and replaced the anchor with
   `E9 99 FF`. Checked all 18 matches and a wrapped IP of `FFFF`.
   Replaced the anchor with `EB 00 90` and checked that the complete
   table matched only in padded-short mode. Summed both score groups
   and the zero-hit count for every real-image scan to verify total
   coverage. Compared the Pegasus anchor addresses with saved
   function extents and reran that comparison with unconfirmed
   candidates included to account for the third hit. These are extent
   checks, since the exported ranges can contain holes.
6. Used `git check-ignore` to verify that the local `paths.ini`
   is ignored. No Ghidra project or hardware access was needed.
