# Windows MST capture by action

## Experiment identity

- Group: `windows_mst_daisychain_etw_parse`
- Name: `capture_display_actions`

## Objective

Capture the Windows display path around DP 1.2 enable, individual Netflix
thumbnail hovers, and DP 1.2 disable on the Dell U2414H. Compare hovers with
and without visible symptoms and align the first affected video frame with
Windows graphics events and display-state samples.

## Hypotheses and acceptance criteria

Each action should have its own raw ETL, action marker, polling timeline,
and capture status. Verify that camera footage and Windows timestamps can
be aligned, that polling holds its intended cadence under load, and that
ETW loss counts are available. Use symptom-free hovers as comparisons.

## Canonical inputs

The primary input will be a new capture on the Windows NVIDIA test system.
Start with DP 1.2 disabled and record the initial DP Out connection state,
display modes, Windows build, and NVIDIA driver version.

## Source experiment

- [Previous Windows capture](E:/Projects/xtw100_mojibake/experiments/20261128_155914_displayport_mst_log_collection/artifacts/20261128_174002)
  provides reference ETW settings and output sizes. Validate the settings
  in the new pilot.
- [Ubuntu nouveau display-state experiment](../../../ubuntu_mst_daisychain_logging/2026-12-04_143918_capture_display_state_commands/docs/result_interpretation.md)
  provides the per-action collection and individual command-check pattern.

## Modules and tests

- `src/main.py` coordinates the capture run and exposes annotation
  validation.
- `src/layout.py` creates run and step directories and passes the resolved
  destination into each capture call. Capture functions return status.
- `src/commands.py` defines external command arguments separately from
  execution. Keep capture settings in TOML.
- `src/etw.py`, `src/display_state.py`, `src/nvidia.py`, and
  `src/polling.py` handle their respective collection responsibilities.
  Shared timing and command execution utilities belong in `src/utils.py`.
- `src/parquet_export.py` is a separate offline entry point. It reads a
  finalized ETL and writes provider-specific Parquet files.
- Put unit tests in `test/unit_*.py` and the separate benchmark in
  `test/test_performance_polling.py`. Run individual live collector checks
  through `test/test_live_collectors.py`. Test outputs go under
  `test/artifacts/`. Run unit discovery from the experiment root with
  `python -m unittest discover -s test -p "unit_*.py"`.

## Copied helpers

No helper packages were copied.

## Command-line interface

Run these commands from the experiment root. Brackets indicate optional
arguments. Angle brackets indicate values supplied by the operator.

```text
python -m src.main capture --dpout <connected|disconnected>
python -m src.main validate-annotations <run-directory>
python -m test.test_live_collectors display-state
python -m test.test_live_collectors nvidia
python -m test.test_live_collectors etw [--seconds <duration>]
python -m test.test_live_collectors event-logs --start-utc <timestamp> --end-utc <timestamp>
python -m test.test_performance_polling [--seconds <duration>] [--without-etw]
python -m src.parquet_export <raw-run-directory> [--output-root <directory>]
```

- `capture` starts with DP 1.2 enable and ends with DP 1.2 disable.
  For these steps, press F8 immediately before changing the setting.
  Each step saves automatically after the observation period.
- For hovers, press F8 to start recording and wait for `Hover now` before
  moving the pointer onto a thumbnail. The collector timestamps that cue.
  After the minimum observation period, recording continues while you
  decide. F8 saves the current hover and starts the next baseline. F9 saves
  the current hover and proceeds to DP 1.2 disable. Both keys work while
  the browser has focus.
- The `--dpout` value records the starting topology. Raw captures go
  under `artifacts/`. Film the panels and their LEDs and match the video
  to the numbered steps. The hover cue and DP 1.2 keypress mark approximate
  action times.
- `validate-annotations` reads the selected run's `annotations.yaml` and
  exits with a nonzero status for invalid step names or outcomes.
- `test.test_live_collectors` runs one collector independently and saves its
  results under `test/artifacts/`. Display-state and NVIDIA checks take one
  snapshot each. The ETW check starts and finalizes a trace, with a default
  duration of five seconds. The Event Log check exports the requested
  ISO 8601 UTC time range.
- `test.test_performance_polling` runs the polling benchmark and saves
  its timing results under `test/artifacts/`. Use `--without-etw` for
  a polling-only check from a non-elevated terminal.
- `parquet_export` converts every step's finalized `graphics.etl`. The
  default output is the group's `capture/<run-id>/` directory. It keeps
  the step names, writes `dwm_core.parquet` and `dxgkrnl.parquet` per step,
  and records missing inputs and decoder failures in `export_summary.json`.
  Windows `tracerpt` produces temporary XML during conversion, so allow
  temporary disk space for one decoded step.

Run `capture`, the ETW and Event Log checks, and benchmarks with ETW from
an elevated terminal. Display-state and NVIDIA checks, annotation validation,
and offline Parquet export can run without elevation when the caller can
access their inputs.

## Scripts and execution order

1. Benchmark the Windows display-state and NVIDIA queries separately,
   together, and with ETW active. Compare 50 ms and 100 ms scheduling.
   Record call duration, actual spacing, stalls, errors, and any observable
   evidence of telemetry refresh. Give each source its own worker and skip
   missed deadlines without overlapping calls to the same source.
2. Run the capture through `python -m src.main capture`. Check that the current
   process has elevated administrator privileges before creating the run
   directory or starting any collectors. If it does not, exit with a clear
   message to rerun from an elevated terminal. Record DP 1.2 enable first.
   Record each hover in its own step with a pre-hover baseline and enough
   time to observe delayed flicker or recovery. Align external camera
   footage of the panels with the action markers.
3. After the operator finishes the hover series, capture the DP 1.2
   disable attempt as the final step. Use the supplementary video to
   annotate the outcome later if needed. A failed or interrupted capture
   ends the action sequence and saves the partial run.
4. At run end, export the System, Application, DxgKrnl Admin, and DxgKrnl
   Operational event logs for the run's UTC timestamp range with a short
   margin. Save each channel's export status and result count.
5. Annotate steps manually in `annotations.yaml`. Validate step names and
   accept `flicker`, `delayed_flicker`, `blackout`, `nothing`, or
   `null` for unreviewed steps. Record observed delay when available.
6. Run the separate Parquet exporter when needed. Read the ETL in batches
   and preserve a common timestamp basis across the provider files. Save
   export counts and trace-loss statistics.

## Environment requirements

Windows with the NVIDIA driver, an interactive display session, Python 3.12,
and permission to control an ETW session. Install the packages pinned in
`requirements.txt` into the project environment. PyYAML validates the
annotations and PyArrow writes the offline exports. Verify the available
Windows and NVIDIA APIs on the intended MST topology in the pilot.

## Expected outputs

Create output directories when a run or test writes its first output.
Run directories use local time and the starting DP Out state. Step indices
are zero-padded to preserve chronological sorting.

```text
artifacts/
  <YYYY-MM-DD_HHMMSS_ffffff>_<dpout_connected|dpout_disconnected>/
    000_dp12_enable/
    001_thumbnail/
    002_thumbnail/
    ...
    <next_index>_dp12_disable/
    annotations.yaml
    event_logs/
      System.evtx
      Application.evtx
      Microsoft-Windows-DxgKrnl-Admin.evtx
      Microsoft-Windows-DxgKrnl-Operational.evtx
      status.json

../capture/
  <same-run-id>/
    000_dp12_enable/
      dwm_core.parquet
      dxgkrnl.parquet
    001_thumbnail/
      ...
    export_summary.json
```

Each raw step holds `graphics.etl`, timing and status metadata, and polling
logs. Windows Event Logs are exported once per run under its `artifacts/`
directory. The offline exporter writes derived Parquet files by step in the
shared `capture/` directory.

