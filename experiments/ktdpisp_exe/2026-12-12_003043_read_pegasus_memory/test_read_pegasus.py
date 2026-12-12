"""Offline tests for GProbe packet construction and NVIDIA transfer ordering."""

from contextlib import redirect_stderr
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import call, patch

from dp_aux import AuxError
from read_pegasus import (
    AUX_PACKET_REPLY_DELAY,
    export_capture,
    get_pegasus_aux_ids,
    gprobe_read_frame,
    gprobe_read_memory,
    gprobe_read_memory_block,
    main,
    plan_memory_reads,
    prepare_gprobe_packet,
    read_aux_branch_id,
    read_one_page,
    run_capture,
)


DISPLAY_ID = 0x80061082
TRAILER_REQUEST = bytes.fromhex("51 8d c2 00 00 0b 52 00 43 ff ec 00 00 00 0b 7c")
# Synthetic replies. The trailer data comes from the local Pegasus image.
TRAILER_REPLY = bytes.fromhex("60 90 c2 00 00 0e 52 01 01 00 00 50 45 47 47 bc ff ff 97")
WRONG_OPCODE_REPLY = bytes.fromhex("60 89 c2 00 00 07 06 80 04 00 20 de")
TRAILER_DATA = bytes.fromhex("01 01 00 00 50 45 47 47 bc ff ff")


class PrepareAuxPacketTests(TestCase):
    def test_memory_packet_matches_vendor_trace(self):
        self.assertEqual(prepare_gprobe_packet(0x43FFEC, 11), TRAILER_REQUEST)

    def test_memory_guard_checks_both_ends_of_read(self):
        for address, count in ((-1, 2), (0xFFFFFFFF, 2), (0x400000, 101)):
            with self.subTest(address=address, count=count), self.assertRaises(ValueError):
                prepare_gprobe_packet(address, count)
        packet = prepare_gprobe_packet(0xFFFFFFFF, 1)
        self.assertEqual(packet[7:15], bytes.fromhex("ff ff ff ff 00 00 00 01"))

    def test_memory_packet_accepts_address_zero(self):
        self.assertEqual(prepare_gprobe_packet(0, 16)[7:15], bytes.fromhex("00 00 00 00 00 00 00 10"))


class MemoryRangeTests(TestCase):
    def test_plan_splits_at_boundary_and_honors_100_byte_cap(self):
        self.assertEqual(plan_memory_reads(0x40FFFA, 207), [
            (0x40FFFA, 6), (0x410000, 100), (0x410064, 100), (0x4100C8, 1),
        ])

    def test_read_rejects_invalid_range_before_any_transfer(self):
        with patch("dp_aux.aux_transfer") as transfer, self.assertRaises(ValueError):
            gprobe_read_memory(DISPLAY_ID, 0xFFFFFF00, 257)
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
    @patch("read_pegasus.gprobe_read_memory_block")
    def test_read_one_page_uses_ten_full_blocks_and_one_tail(self, read_block):
        read_block.side_effect = lambda _display, _address, count: b"a" * count
        self.assertEqual(read_one_page(DISPLAY_ID, 0x400000), b"a" * 1024)
        self.assertEqual(read_block.call_args_list, [
            call(DISPLAY_ID, 0x400000 + index * 100, 100) for index in range(10)
        ] + [call(DISPLAY_ID, 0x4003E8, 24)])

    @patch("read_pegasus.connect_pegasus")
    def test_dump_rejects_unaligned_address_or_count(self, connect):
        with TemporaryDirectory() as directory:
            capture = Path(directory) / "dump.sqlite3"
            for address, count in ((0x400001, 0x400), (0x400000, 0x401)):
                with self.subTest(address=address, count=count):
                    with self.assertRaisesRegex(ValueError, "multiples of 0x400"):
                        run_capture(capture, address, count)
            self.assertFalse(capture.exists())
            connect.assert_not_called()

    @patch("read_pegasus.read_one_page")
    @patch("read_pegasus.connect_pegasus", return_value=DISPLAY_ID)
    def test_dump_leaves_failed_page_unread_and_reuses_saved_pages(self, connect, read_page):
        read_page.side_effect = [b"a" * 1024, AuxError("short block"), b"c" * 1024]
        with TemporaryDirectory() as directory, redirect_stderr(StringIO()) as stderr:
            capture = Path(directory) / "dump.sqlite3"
            first_capture = run_capture(capture, 0x400000, 0xC00)
            self.assertEqual(read_page.call_args_list, [
                call(DISPLAY_ID, 0x400000), call(DISPLAY_ID, 0x400400), call(DISPLAY_ID, 0x400800),
            ])
            self.assertIn("Unread page at 0x00400400", stderr.getvalue())
            connect.reset_mock()
            with patch("sys.argv", ["read_pegasus.py", "export", str(capture)]):
                self.assertEqual(main(), 1)
            connect.assert_not_called()
            self.assertEqual(
                capture.with_suffix(".bin").read_bytes(), b"a" * 1024 + b"\xFF" * 1024 + b"c" * 1024,
            )
            report = json.loads(capture.with_suffix(".missing.json").read_bytes())
            self.assertEqual(report["missing"], [{"address": 0x400400, "size": 1024}])

            read_page.reset_mock()
            read_page.side_effect = [b"b" * 1024]
            run_capture(capture, 0x400400, 0x800)
            read_page.assert_called_once_with(DISPLAY_ID, 0x400400)
            self.assertFalse(export_capture(capture))
            self.assertEqual(capture.with_suffix(".bin").read_bytes(), b"b" * 1024 + b"c" * 1024)
            self.assertFalse(export_capture(capture, first_capture))
            self.assertEqual(
                capture.with_suffix(".bin").read_bytes(), b"a" * 1024 + b"b" * 1024 + b"c" * 1024,
            )

            connect.reset_mock()
            read_page.reset_mock()
            run_capture(capture, 0x400000, 0xC00)
            connect.assert_not_called()
            read_page.assert_not_called()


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
        self.transfer.side_effect = [b"", WRONG_OPCODE_REPLY[:2], WRONG_OPCODE_REPLY[2:]]
        with self.assertRaisesRegex(AuxError, "opcode 0x06, expected 0x52"):
            gprobe_read_memory(DISPLAY_ID, 0x43FFEC, 11)
