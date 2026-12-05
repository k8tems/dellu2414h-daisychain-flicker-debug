import json
import unittest
from contextlib import contextmanager, nullcontext
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep
from unittest.mock import patch

from src import annotations, commands, etw, main, polling
from src.utils import load_config
from test import test_live_collectors


class CollectionTests(unittest.TestCase):
    def test_etw_stops_when_action_fails(self):
        calls = []
        with TemporaryDirectory() as directory:
            path = Path(directory)

            def runner(args):
                calls.append(args[1])
                if args[1] == "stop":
                    (path / "graphics.etl").write_bytes(b"test trace")
                return ""

            with self.assertRaisesRegex(ValueError, "action failure"):
                with etw.recording(path, load_config()["etw"], runner):
                    raise ValueError("action failure")
            status = json.loads((path / "etw_status.json").read_text())
            self.assertEqual(status["errors"], ["action failure"])
            self.assertEqual(calls, ["create", "query", "stop"])

    def test_event_log_command_keeps_filter_in_one_argument(self):
        utc = datetime(2026, 12, 5, tzinfo=UTC)
        args = commands.export_event_log("System", Path("some path/System.evtx"), utc, utc)
        self.assertIn("2026-12-05T00:00:00.000Z", args[4])
        self.assertIn("some path", args[3])
        self.assertEqual(args[-1], "/ow:false")

    def test_event_log_export_saves_four_channels_for_the_same_window(self):
        start = datetime(2026, 12, 5, tzinfo=UTC)
        end = datetime(2026, 12, 5, 0, 1, tzinfo=UTC)
        expected = {
            "System", "Application", "Microsoft-Windows-DxgKrnl-Admin",
            "Microsoft-Windows-DxgKrnl-Operational",
        }
        filters = {}
        with TemporaryDirectory() as directory:
            output = Path(directory) / "event_logs"

            def runner(args):
                if args[1] == "epl":
                    filters[args[2]] = args[4]
                    Path(args[3]).touch()
                    return ""
                return "<Events><Event/></Events>"

            status = etw.export_event_logs(output, start, end, runner)
            self.assertEqual(filters.keys(), expected)
            self.assertEqual(len(set(filters.values())), 1)
            self.assertEqual({path.stem for path in output.glob("*.evtx")}, expected)
            self.assertEqual(status["channels"], dict.fromkeys(expected, {"records": 1}))

    def test_live_etw_check_records_for_requested_duration(self):
        output = Path("test output")
        with (
            patch.object(test_live_collectors, "require_admin"),
            patch.object(test_live_collectors, "create_output", return_value=output) as create,
            patch.object(test_live_collectors, "sleep") as sleep_mock,
            patch.object(etw, "recording", return_value=nullcontext()) as record,
            patch.object(etw, "export_event_logs") as export,
        ):
            self.assertEqual(test_live_collectors.main(["etw", "--seconds", "2"]), 0)
        create.assert_called_once_with("etw")
        record.assert_called_once_with(output, load_config()["etw"])
        sleep_mock.assert_called_once_with(2)
        export.assert_not_called()

    def test_live_event_log_check_exports_requested_window(self):
        output = Path("test output")
        with (
            patch.object(test_live_collectors, "require_admin"),
            patch.object(test_live_collectors, "create_output", return_value=output) as create,
            patch.object(etw, "recording") as record,
            patch.object(etw, "export_event_logs", return_value={"channels": {"System": {"records": 0}}}) as export,
        ):
            self.assertEqual(test_live_collectors.main([
                "event-logs", "--start-utc", "2026-12-05T00:00:00Z",
                "--end-utc", "2026-12-05T00:01:00Z",
            ]), 0)
        create.assert_called_once_with("event-logs")
        export.assert_called_once_with(
            output, datetime(2026, 12, 5, tzinfo=UTC), datetime(2026, 12, 5, 0, 1, tzinfo=UTC)
        )
        record.assert_not_called()

    def test_elevation_failure_precedes_run_creation(self):
        with patch.object(main, "require_admin", side_effect=PermissionError("elevation needed")):
            with patch.object(main.layout, "create_run") as create:
                self.assertEqual(main.main(["capture", "--dpout", "connected"]), 1)
                create.assert_not_called()

    def test_step_starts_both_pollers_using_repository_config(self):
        settings = load_config()
        with TemporaryDirectory() as directory:
            run = Path(directory)
            output = run / "000_dp12_enable"
            with (
                patch.object(etw, "recording", return_value=nullcontext()) as record,
                patch.object(polling, "workers", return_value=nullcontext({})) as poll,
                patch.object(main, "observe"),
            ):
                result = main.capture_step(run, [], "dp12_enable", "enable DP 1.2", settings)
            self.assertEqual(result["status"], "completed")
            record.assert_called_once_with(output, settings["etw"])
            poll.assert_called_once_with(output, {
                "display_state": settings["timing"]["display_interval_ms"],
                "nvidia": settings["timing"]["nvidia_interval_ms"],
            })

    def test_hover_waits_for_continue_or_finish_while_recording(self):
        settings = load_config()
        for decision in (main.F8, main.F9):
            with self.subTest(decision=decision), TemporaryDirectory() as directory:
                run = Path(directory)
                events = []

                @contextmanager
                def recording(*args):
                    events.append("recording started")
                    yield
                    events.append("recording saved")

                def choose(*keys):
                    self.assertEqual(keys, (main.F8, main.F9))
                    marker = json.loads((run / "000_thumbnail" / "action_marker.json").read_text())
                    self.assertEqual(marker["source"], "hover_cue")
                    events.append("operator chose")
                    return decision

                with (
                    patch.object(main, "step_recording", side_effect=recording),
                    patch.object(main, "wait_key", side_effect=choose),
                    patch.object(main, "sleep"),
                ):
                    result = main.capture_step(run, [], "thumbnail", None, settings)
                self.assertEqual(events, ["recording started", "operator chose", "recording saved"])
                self.assertEqual(result["status"], "completed")
                self.assertEqual(result["next_hover"], decision == main.F8)

    def test_dp12_observation_saves_without_waiting_for_f9(self):
        settings = load_config()["timing"]
        with TemporaryDirectory() as directory:
            output = Path(directory)
            with patch.object(main, "wait_key") as wait, patch.object(main, "sleep"):
                main.observe(output, "change DP 1.2", settings)
            wait.assert_called_once_with(main.F8)
            marker = json.loads((output / "action_marker.json").read_text())
            self.assertEqual(marker["source"], "operator_f8")

    def test_disable_runs_only_after_the_operator_finishes_the_hover_series(self):
        for hover_status in ("completed", "incomplete", "interrupted"):
            with self.subTest(hover_status=hover_status), TemporaryDirectory() as directory:
                run = Path(directory)
                calls = []
                finished = hover_status == "completed"
                def step(root, entries, action, instruction, settings):
                    calls.append(action)
                    output = main.layout.create_step(root, len(entries), action)
                    status = "incomplete" if action == "thumbnail" and not finished else "completed"
                    result = {"step": output.name, "status": status}
                    if action == "thumbnail":
                        result["next_hover"] = calls.count("thumbnail") == 1
                    entries.append(result)
                    if action == "thumbnail" and hover_status == "interrupted":
                        raise KeyboardInterrupt
                    return result

                with (
                    patch.object(main, "require_admin"),
                    patch.object(main.layout, "create_run", return_value=run),
                    patch.object(main, "best_effort_snapshot", return_value={}),
                    patch.object(main, "capture_step", side_effect=step),
                    patch("builtins.input", return_value="ready") as read_input,
                    patch.object(main, "wait_key", return_value=main.F8) as wait,
                    patch.object(main, "sleep"),
                    patch.object(etw, "export_event_logs", return_value={"channels": {}}) as export,
                ):
                    self.assertEqual(main.capture("connected", load_config()), 0 if finished else 1)
                    export.assert_called_once()
                    self.assertEqual(export.call_args.args[0], run / "event_logs")
                    read_input.assert_called_once()
                    wait.assert_called_once_with(main.F8, main.F9)
                expected = ["dp12_enable", "thumbnail"]
                if finished:
                    expected.extend(["thumbnail", "dp12_disable"])
                self.assertEqual(calls, expected)
                self.assertEqual(annotations.validate(run), len(expected))

    def test_nonnumeric_or_duplicate_yaml_outcomes_fail(self):
        with TemporaryDirectory() as directory:
            run = Path(directory)
            step = "001_thumbnail"
            (run / step).mkdir()
            annotations.create(run, [step])
            self.assertEqual(annotations.validate(run), 1)
            path = run / "annotations.yaml"
            path.write_text(f"steps:\n  {step}: {{outcome: flicker, outcome: nothing}}\n")
            with self.assertRaisesRegex(ValueError, "duplicate"):
                annotations.validate(run)
            path.write_text(f"steps:\n  {step}: {{outcome: delayed_flcker}}\n")
            with self.assertRaisesRegex(ValueError, "invalid outcome"):
                annotations.validate(run)

    def test_poll_records_duration_and_does_not_catch_up_with_overlapping_calls(self):
        with TemporaryDirectory() as directory:
            path = Path(directory)
            interval = 5

            def slow_sample():
                sleep(0.03)
                return {"works": True}

            with patch.dict(polling.SOURCES, {"display_state": lambda: nullcontext(slow_sample)}):
                with polling.workers(path, {"display_state": interval}):
                    sleep(0.09)
            rows = [json.loads(line) for line in (path / "display_state.jsonl").read_text().splitlines()]
            self.assertTrue(rows)
            self.assertTrue(all(row["missed_deadlines"] > 0 for row in rows))
            for previous, current in zip(rows, rows[1:]):
                self.assertGreaterEqual(current["start"]["monotonic_ns"], previous["end"]["monotonic_ns"])
