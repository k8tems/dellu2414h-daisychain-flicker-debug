"""Offline tests for GProbe packet construction and NVIDIA transfer ordering."""

from contextlib import redirect_stderr
from io import StringIO
from unittest import TestCase
from unittest.mock import Mock, call, patch

from read_pegasus import (
    AuxError,
    GPROBE_READ_MEMORY,
    GPROBE_READ_REGISTER,
    aux_find_pegasus,
    aux_probe_port,
    aux_read_gprobe_frame,
    gprobe_read_memory,
    gprobe_read_register,
    prepare_aux_packet,
)


TRAILER_REQUEST = bytes.fromhex("51 8d c2 00 00 0b 52 00 43 ff ec 00 00 00 0b 7c")
REGISTER_REQUEST = bytes.fromhex("51 87 c2 00 00 05 06 80 04 f3")
# Synthetic replies. The trailer data comes from the local Pegasus image.
TRAILER_REPLY = bytes.fromhex("60 90 c2 00 00 0e 52 01 01 00 00 50 45 47 47 bc ff ff 97")
REGISTER_REPLY = bytes.fromhex("60 89 c2 00 00 07 06 80 04 00 20 de")
TRAILER_DATA = bytes.fromhex("01 01 00 00 50 45 47 47 bc ff ff")


class PrepareAuxPacketTests(TestCase):
    def test_memory_packet_matches_vendor_trace(self):
        packet = prepare_aux_packet(GPROBE_READ_MEMORY, 0x43FFEC, 11)
        self.assertEqual(packet.frame, TRAILER_REQUEST)

    def test_register_packet_matches_vendor_trace(self):
        packet = prepare_aux_packet(GPROBE_READ_REGISTER, 0x8004)
        self.assertEqual(packet.frame, REGISTER_REQUEST)

    def test_memory_guard_checks_both_ends_of_read(self):
        for address, count in ((0x8004, 2), (0xFFFFFF, 2), (0x43FFEC, 123)):
            with self.subTest(address=address, count=count), self.assertRaises(ValueError):
                prepare_aux_packet(GPROBE_READ_MEMORY, address, count)
        packet = prepare_aux_packet(GPROBE_READ_MEMORY, 0xFFFFFF, 1)
        self.assertEqual(packet.frame[7:15], bytes.fromhex("00 ff ff ff 00 00 00 01"))

    def test_register_address_must_fit_in_16_bits(self):
        with self.assertRaises(ValueError):
            prepare_aux_packet(GPROBE_READ_REGISTER, 0x10000)


class GProbeTransferTests(TestCase):
    def setUp(self):
        self.transfer = Mock()

    def test_probe_port_reads_branch_id(self):
        self.transfer.return_value = b"PEGGG\0"
        self.assertEqual(aux_probe_port(self.transfer), b"PEGGG\0")
        self.transfer.assert_called_once_with(1, 0x00503, 6)

    def test_discovery_uses_first_pegasus_app_port(self):
        self.transfer.side_effect = [AuxError("unavailable"), b"Dp1.4\0", b"PEGGG\0"]
        with redirect_stderr(StringIO()):
            display_id, branch_id = aux_find_pegasus(
                self.transfer, [0x1111, 0x2222, 0x3333, 0x4444]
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
            aux_find_pegasus(self.transfer, [0x80061082]),
            (0x80061082, b"Dp4320"),
        )
        self.transfer.assert_called_once_with(0x80061082, 1, 0x00503, 6)

    def test_discovery_fails_without_a_matching_branch(self):
        self.transfer.return_value = b"Dp1.4\0"
        stderr = StringIO()
        with redirect_stderr(stderr), self.assertRaisesRegex(AuxError, "No supported Pegasus"):
            aux_find_pegasus(self.transfer, [0x1111])
        self.assertIn("Dp1.4", stderr.getvalue())
        self.transfer.assert_called_once_with(0x1111, 1, 0x00503, 6)

    def test_read_gprobe_frame_assembles_aux_transfers(self):
        self.transfer.side_effect = [
            TRAILER_REPLY[:2], TRAILER_REPLY[2:18], TRAILER_REPLY[18:],
        ]
        self.assertEqual(aux_read_gprobe_frame(self.transfer), TRAILER_REPLY)
        self.assertEqual(self.transfer.call_args_list, [
            call(6, 0x60, 2),
            call(6, 0x60, 16),
            call(3, 0x60, 1),
        ])

    @patch("read_pegasus.sleep")
    def test_memory_read_sends_command_and_returns_payload(self, mock_sleep):
        self.transfer.side_effect = [
            b"", TRAILER_REPLY[:2], TRAILER_REPLY[2:18], TRAILER_REPLY[18:],
        ]
        self.assertEqual(gprobe_read_memory(self.transfer, 0x43FFEC, 11), TRAILER_DATA)
        self.assertEqual(self.transfer.call_args_list, [
            call(2, 0x60, 16, TRAILER_REQUEST),
            call(6, 0x60, 2),
            call(6, 0x60, 16),
            call(3, 0x60, 1),
        ])
        mock_sleep.assert_called_once_with(0.020)

    @patch("read_pegasus.sleep")
    def test_register_read_returns_big_endian_value(self, mock_sleep):
        self.transfer.side_effect = [b"", REGISTER_REPLY[:2], REGISTER_REPLY[2:]]
        self.assertEqual(gprobe_read_register(self.transfer, 0x8004), 0x0020)
        self.assertEqual(self.transfer.call_args_list, [
            call(2, 0x60, 10, REGISTER_REQUEST),
            call(6, 0x60, 2),
            call(3, 0x60, 10),
        ])
        mock_sleep.assert_called_once_with(0.010)

    @patch("read_pegasus.sleep")
    def test_short_valid_memory_reply_warns_and_returns_data(self, _mock_sleep):
        self.transfer.side_effect = [
            b"", TRAILER_REPLY[:2], TRAILER_REPLY[2:18], TRAILER_REPLY[18:],
        ]
        stderr = StringIO()
        with redirect_stderr(stderr):
            self.assertEqual(gprobe_read_memory(self.transfer, 0x43FFEC, 12), TRAILER_DATA)
        self.assertIn("requested 12 bytes, received 11", stderr.getvalue())

    @patch("read_pegasus.sleep")
    def test_bad_checksum_is_rejected(self, _mock_sleep):
        bad_checksum = bytes([TRAILER_REPLY[-1] ^ 1])
        self.transfer.side_effect = [
            b"", TRAILER_REPLY[:2], TRAILER_REPLY[2:18], bad_checksum,
        ]
        with self.assertRaisesRegex(AuxError, "checksum mismatch"):
            gprobe_read_memory(self.transfer, 0x43FFEC, 11)
