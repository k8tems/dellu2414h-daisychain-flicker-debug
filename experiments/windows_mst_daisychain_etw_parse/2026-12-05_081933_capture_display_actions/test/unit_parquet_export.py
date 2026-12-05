import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pyarrow.parquet as pq

from src import parquet_export as exporter

EVENTS = """<Events xmlns="http://schemas.microsoft.com/win/2004/08/events/event">
<Event><System><Provider Guid="{9e814aad-3204-11d2-9a82-006008a86939}"/>
<TimeCreated SystemTime="2026-11-28T17:40:02.5952870+08:59"/></System><EventData>
<Data Name="EventsLost">17</Data><Data Name="StartTime">134403288025952870</Data>
</EventData></Event>
<Event><System><Provider Guid="{802ec45a-1e99-4b83-9920-87c98277ba9d}"/>
<EventID>105</EventID><TimeCreated SystemTime="2026-11-28T17:40:02.5952871+08:59"/>
<Execution ProcessID="0x2A" ThreadID="2"/></System><EventData><Data>opaque</Data></EventData></Event>
<Event><System><Provider Name="Microsoft-Windows-Dwm-Core"/>
<EventID>29</EventID><TimeCreated SystemTime="2026-11-28T17:40:02.5952872+09:00"/></System></Event>
</Events>"""


class ExportTests(unittest.TestCase):
    def test_separates_providers_and_retains_clock_precision(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            source = output / "input.xml"
            source.write_text(EVENTS, encoding="utf-8")
            with patch.object(exporter, "BATCH_ROWS", 1):
                results = exporter.write_provider_files(source, output)
            self.assertEqual(results["other_records"], 1)
            self.assertEqual(results["header_loss_fields"], {"EventsLost": 17})
            self.assertEqual(results["header_timestamp_correction_ns"], -60_000_000_000)
            columns = ["event_id", "process_id", "payload_xml"]
            dxg = pq.read_table(output / "dxgkrnl.parquet", columns=columns).to_pylist()[0]
            dwm = pq.read_table(output / "dwm_core.parquet", columns=columns).to_pylist()[0]
            self.assertEqual((dxg["event_id"], dwm["event_id"]), (105, 29))
            self.assertEqual(dxg["process_id"], 42)
            self.assertIn("opaque", dxg["payload_xml"])
            dxg_time = pq.read_table(output / "dxgkrnl.parquet")["timestamp_utc"].cast("int64")[0].as_py()
            dwm_time = pq.read_table(output / "dwm_core.parquet")["timestamp_utc"].cast("int64")[0].as_py()
            self.assertEqual(dxg_time, 1_795_855_202_595_287_100)
            self.assertEqual(dwm_time - dxg_time, 100)

    def test_preserves_run_and_step_names_and_reports_missing_etl(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            run = root / "raw" / "run_id"
            step = run / "000_dp12_enable"
            step.mkdir(parents=True)
            (step / "graphics.etl").write_bytes(b"fake")
            (run / "001_thumbnail").mkdir()

            def runner(args, timeout):
                Path(args[args.index("-o") + 1]).write_text(EVENTS)

            original = exporter.convert_step
            with patch.object(exporter, "convert_step", side_effect=lambda s, t: original(s, t, runner)):
                self.assertEqual(exporter.convert_run(run, root / "capture"), 1)
                self.assertEqual(exporter.convert_run(run, root / "capture"), 1)
            output = root / "capture" / "run_id"
            self.assertTrue((output / step.name / "dwm_core.parquet").is_file())
            self.assertIn('"status": "already_exported"', (output / "export_summary.json").read_text())
            self.assertIn('"status": "missing_etl"', (output / "export_summary.json").read_text())
