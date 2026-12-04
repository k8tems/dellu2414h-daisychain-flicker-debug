from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import controller
from common import Settings


class FakeLogger:
    events: list[str] = []

    def __init__(self, settings: Settings, block_dir: Path) -> None:
        self.block_dir = block_dir

    def start(self) -> None:
        self.events.append("logger_start")

    def record_operator_confirmation(self) -> None:
        self.events.append("operator_confirmed")

    def stop(self) -> None:
        self.events.append("logger_stop")


class CapturePhaseTests(unittest.TestCase):
    def setUp(self) -> None:
        FakeLogger.events = []
        self.settings = Settings(
            host_alias="test-host",
            command_timeout_seconds=1,
            settle_seconds=2,
        )

    def test_snapshot_and_logging_order(self) -> None:
        events: list[str] = []

        def snapshot(settings: Settings, path: Path) -> None:
            events.append(path.name)

        FakeLogger.events = events
        with tempfile.TemporaryDirectory() as temporary_directory:
            with (
                patch.object(controller, "capture_snapshot", side_effect=snapshot),
                patch.object(controller, "ContinuousPhaseLogs", FakeLogger),
                patch("builtins.input", return_value=""),
                patch.object(
                    controller.time,
                    "sleep",
                    side_effect=lambda seconds: events.append(f"sleep:{seconds}"),
                ),
            ):
                controller.capture_phase(
                    self.settings,
                    "enable_dp12",
                    "Enable DP 1.2.",
                    Path(temporary_directory) / "enable_dp12",
                )

        self.assertEqual(
            events,
            [
                "start.json",
                "logger_start",
                "operator_confirmed",
                "sleep:2",
                "logger_stop",
                "end.json",
            ],
        )

    def test_logger_stops_when_operator_prompt_fails(self) -> None:
        events: list[str] = []
        FakeLogger.events = events
        with tempfile.TemporaryDirectory() as temporary_directory:
            with (
                patch.object(
                    controller,
                    "capture_snapshot",
                    side_effect=lambda settings, path: events.append(path.name),
                ),
                patch.object(controller, "ContinuousPhaseLogs", FakeLogger),
                patch("builtins.input", side_effect=KeyboardInterrupt),
            ):
                with self.assertRaises(KeyboardInterrupt):
                    controller.capture_phase(
                        self.settings,
                        "enable_dp12",
                        "Enable DP 1.2.",
                        Path(temporary_directory) / "enable_dp12",
                    )

        self.assertEqual(events, ["start.json", "logger_start", "logger_stop"])


class ControllerDefinitionTests(unittest.TestCase):
    def test_phase_order_is_fixed(self) -> None:
        self.assertEqual(
            [phase for phase, _ in controller._PHASES],
            ["enable_dp12", "disable_dp12_hidden"],
        )

    def test_cli_accepts_only_declared_dp_out_states(self) -> None:
        parser = controller.build_parser()
        connected = parser.parse_args(["run", "--dp-out-state", "connected"])
        disconnected = parser.parse_args(
            ["run", "--dp-out-state", "disconnected"]
        )

        self.assertEqual(connected.dp_out_state, "connected")
        self.assertEqual(disconnected.dp_out_state, "disconnected")


if __name__ == "__main__":
    unittest.main()
