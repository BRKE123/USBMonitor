import socket
import unittest
from monitor import headers, pipeline_spec, send_packet


class MonitorTests(unittest.TestCase):
    def test_annex_b(self):
        raw = bytes.fromhex("00000109f0 00000001674280 00000168ce 00000165f2")
        self.assertEqual(headers(raw), [bytes.fromhex("00000001674280"), bytes.fromhex("0000000168ce")])

    def test_incomplete_header(self):
        self.assertIsNone(headers(bytes.fromhex("0000016742")))
        self.assertIsNone(headers(b""))

    def test_packets(self):
        a, b = socket.socketpair()
        with a, b:
            send_packet(a, b"abc")
            send_packet(a, b"")
            a.shutdown(socket.SHUT_WR)
            with b.makefile("rb") as stream:
                self.assertEqual(stream.read(), bytes.fromhex("00000003 616263 00000000"))

    def test_encoder_output(self):
        spec = pipeline_spec(5)
        self.assertIn("path=5", spec)
        self.assertIn("width=1280,height=800", spec)
        self.assertIn("stream-format=byte-stream,alignment=au", spec)
        self.assertNotIn("leaky=", spec.split("x264enc")[1])
