from __future__ import annotations

import json
import subprocess
import unittest
from unittest.mock import patch

from collection_commands import collect_command_outputs
from common import Settings


EXPECTED_IDENTIFIERS = {
    "connector_inventory",
    "connector_status",
    "connector_enabled",
    "connector_modes",
    "edid_metadata",
    "edid_base64",
    "drm_debugfs_inventory",
    "drm_atomic_state",
    "mst_debugfs_inventory",
    "gnome_logical_displays",
    "display_driver",
}


class CollectionCommandTests(unittest.TestCase):
    def setUp(self) -> None:
        self.settings = Settings(
            host_alias="test-host",
            command_timeout_seconds=2,
            settle_seconds=0,
        )

    @patch("collection_commands.subprocess.run")
    def test_success_is_json_serializable(self, run_mock) -> None:
        run_mock.return_value = subprocess.CompletedProcess(
            args=["ssh"], returncode=0, stdout="sample\n", stderr=""
        )

        captured = collect_command_outputs(self.settings)

        self.assertEqual(set(captured["results"]), EXPECTED_IDENTIFIERS)
        for result in captured["results"].values():
            self.assertEqual(result["returncode"], 0)
            self.assertEqual(result["stdout"], "sample\n")
            self.assertEqual(result["status"], "success")
        json.dumps(captured)

    @patch("collection_commands.subprocess.run")
    def test_nonzero_exit_does_not_abort_collection(self, run_mock) -> None:
        run_mock.return_value = subprocess.CompletedProcess(
            args=["ssh"], returncode=7, stdout="partial", stderr="known error"
        )

        captured = collect_command_outputs(self.settings)

        self.assertEqual(set(captured["results"]), EXPECTED_IDENTIFIERS)
        for result in captured["results"].values():
            self.assertEqual(result["returncode"], 7)
            self.assertEqual(result["stderr"], "known error")
            self.assertEqual(result["status"], "nonzero_exit")

    @patch("collection_commands.subprocess.run")
    def test_timeout_is_serialized(self, run_mock) -> None:
        run_mock.side_effect = subprocess.TimeoutExpired(
            cmd=["ssh"], timeout=2, output=b"partial", stderr=b"stalled"
        )

        captured = collect_command_outputs(self.settings)

        for result in captured["results"].values():
            self.assertIsNone(result["returncode"])
            self.assertEqual(result["stdout"], "partial")
            self.assertEqual(result["stderr"], "stalled")
            self.assertTrue(result["timed_out"])
            self.assertEqual(result["status"], "timeout")
        json.dumps(captured)


if __name__ == "__main__":
    unittest.main()

