import json
import unittest
from contextlib import nullcontext
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep
from unittest.mock import patch

from src import annotations, commands, etw, main, polling
from src.utils import load_config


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

    def test_elevation_failure_precedes_run_creation(self):
        with patch.object(main, "require_admin", side_effect=PermissionError("elevation needed")):
            with patch.object(main.layout, "create_run") as create:
                self.assertEqual(main.main(["capture", "--dpout", "connected"]), 1)
                create.assert_not_called()

    def test_failed_hover_still_runs_disable_and_exports_event_logs(self):
        with TemporaryDirectory() as directory:
            run = Path(directory)
            calls = []

            def step(root, entries, action, instruction, settings):
                calls.append(action)
                output = main.layout.create_step(root, len(entries), action)
                result = {
                    "step": output.name,
                    "status": "incomplete" if action == "thumbnail" else "completed",
                }
                entries.append(result)
                return output, result

            with (
                patch.object(main, "require_admin"),
                patch.object(main.layout, "create_run", return_value=run),
                patch.object(main.layout, "SHARED_CAPTURE", run / "derived"),
                patch.object(main, "best_effort_snapshot", return_value={}),
                patch.object(main, "capture_step", side_effect=step),
                patch.object(main, "ask", side_effect=["ready", "hover", "unknown", "no"]),
                patch.object(main, "sleep"),
                patch.object(etw, "export_event_logs", return_value={"channels": {}}) as export,
            ):
                self.assertEqual(main.capture("connected", load_config()), 1)
                export.assert_called_once()
            self.assertEqual(calls, ["dp12_enable", "thumbnail", "dp12_disable"])
            self.assertEqual(annotations.validate(run), 3)
            status = json.loads((run / "002_dp12_disable" / "step.json").read_text())
            self.assertEqual((status["disable_confirmed"], status["picture_returned"]), ("unknown", "no"))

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
