"""Offline tests for GProbe packet construction and NVIDIA transfer ordering."""

from contextlib import redirect_stderr
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import call, patch

import db
from dp_aux import AuxError
from read_pegasus import (
    AUX_PACKET_REPLY_DELAY,
    GPROBE_READ_MEMORY,
    GPROBE_READ_REGISTER,
    export_capture,
    get_pegasus_aux_ids,
    gprobe_read_frame,
    gprobe_read_memory,
    gprobe_read_memory_block,
    gprobe_read_register,
    main,
    plan_memory_reads,
    prepare_gprobe_packet,
    read_aux_branch_id,
    run_capture,
)


DISPLAY_ID = 0x80061082
TRAILER_REQUEST = bytes.fromhex("51 8d c2 00 00 0b 52 00 43 ff ec 00 00 00 0b 7c")
REGISTER_REQUEST = bytes.fromhex("51 87 c2 00 00 05 06 80 04 f3")
# Synthetic replies. The trailer data comes from the local Pegasus image.
TRAILER_REPLY = bytes.fromhex("60 90 c2 00 00 0e 52 01 01 00 00 50 45 47 47 bc ff ff 97")
REGISTER_REPLY = bytes.fromhex("60 89 c2 00 00 07 06 80 04 00 20 de")
TRAILER_DATA = bytes.fromhex("01 01 00 00 50 45 47 47 bc ff ff")


class PrepareAuxPacketTests(TestCase):
    def test_memory_packet_matches_vendor_trace(self):
        packet = prepare_gprobe_packet(GPROBE_READ_MEMORY, 0x43FFEC, 11)
        self.assertEqual(packet.frame, TRAILER_REQUEST)

    def test_register_packet_matches_vendor_trace(self):
        packet = prepare_gprobe_packet(GPROBE_READ_REGISTER, 0x8004)
        self.assertEqual(packet.frame, REGISTER_REQUEST)

    def test_memory_guard_checks_both_ends_of_read(self):
        for address, count in ((0x8004, 2), (0xFFFFFF, 2), (0x400000, 101)):
            with self.subTest(address=address, count=count), self.assertRaises(ValueError):
                prepare_gprobe_packet(GPROBE_READ_MEMORY, address, count)
        packet = prepare_gprobe_packet(GPROBE_READ_MEMORY, 0xFFFFFF, 1)
        self.assertEqual(packet.frame[7:15], bytes.fromhex("00 ff ff ff 00 00 00 01"))

    def test_register_address_must_fit_in_16_bits(self):
        with self.assertRaises(ValueError):
            prepare_gprobe_packet(GPROBE_READ_REGISTER, 0x10000)


class MemoryRangeTests(TestCase):
    def test_plan_splits_at_boundary_and_honors_100_byte_cap(self):
        self.assertEqual(plan_memory_reads(0x40FFFA, 207), [
            (0x40FFFA, 6), (0x410000, 100), (0x410064, 100), (0x4100C8, 1),
        ])

    def test_read_rejects_invalid_range_before_any_transfer(self):
        with patch("dp_aux.aux_transfer") as transfer, self.assertRaises(ValueError):
            gprobe_read_memory(DISPLAY_ID, 0xFFFF00, 257)
        transfer.assert_not_called()

    @patch("read_pegasus.gprobe_read_memory_block")
    def test_read_joins_blocks_in_address_order(self, read_block):
        read_block.side_effect = [b"a" * 100, b"b" * 25]
        self.assertEqual(
            gprobe_read_memory(DISPLAY_ID, 0x400000, 125),
            b"a" * 100 + b"b" * 25,
        )
        self.assertEqual(read_block.call_args_list, [
            call(DISPLAY_ID, 0x400000, 100), call(DISPLAY_ID, 0x400064, 25),
        ])

    @patch("read_pegasus.gprobe_read_memory_block")
    def test_read_stops_on_short_block(self, read_block):
        read_block.side_effect = [b"a" * 100, b"b" * 99]
        with self.assertRaisesRegex(AuxError, "0x00400064.*received 99"):
            gprobe_read_memory(DISPLAY_ID, 0x400000, 201)
        self.assertEqual(read_block.call_args_list, [
            call(DISPLAY_ID, 0x400000, 100), call(DISPLAY_ID, 0x400064, 100),
        ])


class CaptureTests(TestCase):
    @patch("read_pegasus.gprobe_read_memory_block", return_value=b"e")
    @patch("read_pegasus.connect_pegasus", return_value=DISPLAY_ID)
    def test_shifted_range_reuses_legacy_blocks(self, connect, read_block):
        with TemporaryDirectory() as directory:
            capture = Path(directory) / "legacy.sqlite3"
            with db.open_capture(capture) as connection, connection:
                cursor = connection.cursor()
                cursor.execute("""
                    CREATE TABLE capture (
                        id INTEGER PRIMARY KEY CHECK (id = 1),
                        address INTEGER, size INTEGER, block_limit INTEGER, boundary_size INTEGER
                    )
                """)
                cursor.execute("INSERT INTO capture VALUES (1, 4194304, 4, 100, 65536)")
                cursor.execute("""
                    CREATE TABLE blocks (
                        address INTEGER, size INTEGER, data BLOB, PRIMARY KEY (address, size)
                    )
                """)
                db.store_blocks(cursor, [(0x400000, 4, b"abcd")])

            self.assertFalse(export_capture(capture))
            capture_id = run_capture(capture, 0x400001, 4)
            self.assertEqual(capture_id, 2)
            connect.assert_called_once_with()
            read_block.assert_called_once_with(DISPLAY_ID, 0x400004, 1)
            self.assertFalse(export_capture(capture))
            self.assertEqual(capture.with_suffix(".bin").read_bytes(), b"bcde")
            with db.open_capture(capture, read_only=True) as connection:
                cursor = connection.cursor()
                self.assertEqual(db.load_capture_metadata(cursor, 1)[:2], (0x400000, 4))
                self.assertEqual(db.load_capture_metadata(cursor, 2)[:2], (0x400001, 4))

    def test_export_uses_saved_extents_without_replanning(self):
        with TemporaryDirectory() as directory:
            capture = Path(directory) / "capture.sqlite3"
            with db.open_capture(capture) as connection, connection:
                cursor = connection.cursor()
                db.record_capture(cursor, (0x400000, 12, 100, 0x10000))
                db.store_blocks(cursor, [
                    (0x400007, 2, b"de"), (0x400002, 3, b"abc"),
                ])

            with patch("read_pegasus.plan_memory_reads", side_effect=AssertionError):
                self.assertTrue(export_capture(capture))
            self.assertEqual(
                capture.with_suffix(".bin").read_bytes(),
                b"\xFF\xFFabc\xFF\xFFde\xFF\xFF\xFF",
            )
            report = json.loads(capture.with_suffix(".missing.json").read_bytes())
            self.assertEqual(report["missing"], [
                {"address": 0x400000, "size": 2},
                {"address": 0x400005, "size": 2},
                {"address": 0x400009, "size": 3},
            ])

    @patch("read_pegasus.gprobe_read_memory_block")
    @patch("dp_aux.aux_initialize")
    @patch("dp_aux.aux_transfer", return_value=b"Dp4320")
    def test_capture_exports_gaps_and_resumes_only_missing_blocks(self, transfer, initialize, read_block):
        initialize.return_value = [DISPLAY_ID]
        read_block.side_effect = [b"a" * 100, AuxError("read failed"), b"x" * 4]
        with TemporaryDirectory() as directory:
            capture = Path(directory) / "custom_dump.sqlite3"
            with redirect_stderr(StringIO()):
                run_capture(capture, 0x400000, 205)
                initialize.assert_called_once_with()
                transfer.assert_called_once_with(DISPLAY_ID, 1, 0x00503, 6)
                self.assertTrue(capture.is_file())
                self.assertFalse(capture.with_suffix(".bin").exists())
                initialize.reset_mock()
                with patch("sys.argv", ["read_pegasus.py", "export", str(capture)]):
                    self.assertEqual(main(), 1)
                initialize.assert_not_called()
                self.assertEqual(capture.with_suffix(".bin").read_bytes(),
                                 b"a" * 100 + b"\xFF" * 105)
                report = json.loads(capture.with_suffix(".missing.json").read_bytes())
                self.assertEqual((report["address"], report["size"]), (0x400000, 205))
                self.assertEqual(report["missing"], [{"address": 0x400064, "size": 105}])

                read_block.reset_mock()
                read_block.side_effect = [b"b" * 100, b"c" * 5]
                run_capture(capture, 0x400000, 205)
                initialize.assert_called_once_with()
                self.assertFalse(export_capture(capture))
                self.assertEqual(read_block.call_args_list, [
                    call(DISPLAY_ID, 0x400064, 100), call(DISPLAY_ID, 0x4000C8, 5),
                ])
                self.assertEqual(capture.with_suffix(".bin").read_bytes(),
                                 b"a" * 100 + b"b" * 100 + b"c" * 5)
                report = json.loads(capture.with_suffix(".missing.json").read_bytes())
                self.assertEqual(report["missing"], [])
                initialize.reset_mock()
                transfer.reset_mock()
                read_block.reset_mock()
                run_capture(capture, 0x400000, 205)
                initialize.assert_not_called()
                transfer.assert_not_called()
                read_block.assert_not_called()


class GProbeTransferTests(TestCase):
    def setUp(self):
        patcher = patch("dp_aux.aux_transfer")
        self.transfer = patcher.start()
        self.addCleanup(patcher.stop)

    def test_read_aux_branch_id(self):
        self.transfer.return_value = b"PEGGG\0"
        self.assertEqual(read_aux_branch_id(DISPLAY_ID), b"PEGGG\0")
        self.transfer.assert_called_once_with(DISPLAY_ID, 1, 0x00503, 6)

    def test_discovery_uses_first_pegasus_app_port(self):
        self.transfer.side_effect = [AuxError("unavailable"), b"Dp1.4\0", b"PEGGG\0"]
        with redirect_stderr(StringIO()):
            display_id, branch_id = get_pegasus_aux_ids(
                [0x1111, 0x2222, 0x3333, 0x4444]
            )
        self.assertEqual((display_id, branch_id), (0x3333, b"PEGGG\0"))
        self.assertEqual(self.transfer.call_args_list, [
            call(0x1111, 1, 0x00503, 6),
            call(0x2222, 1, 0x00503, 6),
            call(0x3333, 1, 0x00503, 6),
        ])

    def test_discovery_accepts_dp4320(self):
        self.transfer.return_value = b"Dp4320"
        self.assertEqual(
            get_pegasus_aux_ids([0x80061082]),
            (0x80061082, b"Dp4320"),
        )
        self.transfer.assert_called_once_with(0x80061082, 1, 0x00503, 6)

    def test_discovery_fails_without_a_matching_branch(self):
        self.transfer.return_value = b"Dp1.4\0"
        stderr = StringIO()
        with redirect_stderr(stderr), self.assertRaisesRegex(AuxError, "No supported Pegasus"):
            get_pegasus_aux_ids([0x1111])
        self.assertIn("Dp1.4", stderr.getvalue())
        self.transfer.assert_called_once_with(0x1111, 1, 0x00503, 6)

    def test_read_gprobe_frame_assembles_raw_aux_transfers(self):
        self.transfer.side_effect = [
            TRAILER_REPLY[:2], TRAILER_REPLY[2:18], TRAILER_REPLY[18:],
        ]
        self.assertEqual(gprobe_read_frame(DISPLAY_ID), TRAILER_REPLY)
        self.assertEqual(self.transfer.call_args_list, [
            call(DISPLAY_ID, 6, 0x60, 2),
            call(DISPLAY_ID, 6, 0x60, 16),
            call(DISPLAY_ID, 3, 0x60, 1),
        ])

    @patch("read_pegasus.sleep")
    def test_memory_read_sends_command_and_returns_payload(self, mock_sleep):
        self.transfer.side_effect = [
            b"", TRAILER_REPLY[:2], TRAILER_REPLY[2:18], TRAILER_REPLY[18:],
        ]
        self.assertEqual(gprobe_read_memory(DISPLAY_ID, 0x43FFEC, 11), TRAILER_DATA)
        self.assertEqual(self.transfer.call_args_list, [
            call(DISPLAY_ID, 2, 0x60, 16, TRAILER_REQUEST),
            call(DISPLAY_ID, 6, 0x60, 2),
            call(DISPLAY_ID, 6, 0x60, 16),
            call(DISPLAY_ID, 3, 0x60, 1),
        ])
        mock_sleep.assert_called_once_with(AUX_PACKET_REPLY_DELAY)

    @patch("read_pegasus.sleep")
    def test_register_read_returns_big_endian_value(self, mock_sleep):
        self.transfer.side_effect = [b"", REGISTER_REPLY[:2], REGISTER_REPLY[2:]]
        self.assertEqual(gprobe_read_register(DISPLAY_ID, 0x8004), 0x0020)
        self.assertEqual(self.transfer.call_args_list, [
            call(DISPLAY_ID, 2, 0x60, 10, REGISTER_REQUEST),
            call(DISPLAY_ID, 6, 0x60, 2),
            call(DISPLAY_ID, 3, 0x60, 10),
        ])
        mock_sleep.assert_called_once_with(AUX_PACKET_REPLY_DELAY)

    @patch("read_pegasus.sleep")
    def test_short_valid_memory_reply_warns_and_returns_data(self, _mock_sleep):
        self.transfer.side_effect = [
            b"", TRAILER_REPLY[:2], TRAILER_REPLY[2:18], TRAILER_REPLY[18:],
        ]
        stderr = StringIO()
        with redirect_stderr(stderr):
            self.assertEqual(gprobe_read_memory_block(DISPLAY_ID, 0x43FFEC, 12), TRAILER_DATA)
        self.assertIn("requested 12 bytes, received 11", stderr.getvalue())

    @patch("read_pegasus.sleep")
    def test_bad_checksum_is_rejected(self, _mock_sleep):
        bad_checksum = bytes([TRAILER_REPLY[-1] ^ 1])
        self.transfer.side_effect = [
            b"", TRAILER_REPLY[:2], TRAILER_REPLY[2:18], bad_checksum,
        ]
        with self.assertRaisesRegex(AuxError, "checksum mismatch"):
            gprobe_read_memory(DISPLAY_ID, 0x43FFEC, 11)

    @patch("read_pegasus.sleep")
    def test_valid_frame_with_wrong_opcode_is_rejected(self, _mock_sleep):
        self.transfer.side_effect = [b"", REGISTER_REPLY[:2], REGISTER_REPLY[2:]]
        with self.assertRaisesRegex(AuxError, "opcode 0x06, expected 0x52"):
            gprobe_read_memory(DISPLAY_ID, 0x43FFEC, 11)
