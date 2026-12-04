from __future__ import annotations

import subprocess
import unittest
from unittest.mock import patch

import collection_commands
from common import Settings


class CollectionCommandTests(unittest.TestCase):
    def setUp(self) -> None:
        self.settings = Settings(
            host_alias="test-host",
            command_timeout_seconds=3,
            settle_seconds=0,
        )

    @patch.object(collection_commands.subprocess, "run")
    def test_success_and_nonzero_results_are_serialized(self, run) -> None:
        run.side_effect = [
            subprocess.CompletedProcess([], 0, "output", ""),
            subprocess.CompletedProcess([], 7, "partial", "failure"),
        ]

        success = collection_commands._run_remote_command(
            self.settings, "success", "true"
        )
        failure = collection_commands._run_remote_command(
            self.settings, "failure", "false"
        )

        self.assertEqual(success["status"], "success")
        self.assertEqual(success["stdout"], "output")
        self.assertEqual(failure["status"], "nonzero_exit")
        self.assertEqual(failure["returncode"], 7)
        self.assertEqual(failure["stderr"], "failure")

    @patch.object(collection_commands.subprocess, "run")
    def test_timeout_output_is_json_serializable_text(self, run) -> None:
        run.side_effect = subprocess.TimeoutExpired(
            ["ssh"], 3, output=b"partial-output", stderr=b"partial-error"
        )

        result = collection_commands._run_remote_command(
            self.settings, "timeout", "sleep 30"
        )

        self.assertEqual(result["status"], "timeout")
        self.assertTrue(result["timed_out"])
        self.assertEqual(result["stdout"], "partial-output")
        self.assertEqual(result["stderr"], "partial-error")

    def test_collection_continues_after_individual_failure(self) -> None:
        commands = {"first": "first-command", "second": "second-command"}
        with (
            patch.object(collection_commands, "_COLLECTION_COMMANDS", commands),
            patch.object(
                collection_commands,
                "_run_remote_command",
                side_effect=[
                    {"status": "nonzero_exit"},
                    {"status": "success"},
                ],
            ) as run_remote,
        ):
            result = collection_commands.collect_command_outputs(self.settings)

        self.assertEqual(run_remote.call_count, 2)
        self.assertEqual(result["results"]["first"]["status"], "nonzero_exit")
        self.assertEqual(result["results"]["second"]["status"], "success")


if __name__ == "__main__":
    unittest.main()
