import socket
import threading
import unittest
from datetime import datetime

from nxtp import protocol as p
from nxtp.client import receive_response, run_exchange
from nxtp.config import ClientConfig


class ProtocolTests(unittest.TestCase):
    def test_encode_request_matches_reference(self):
        # cet: 01 03 'c' 'e' 't' checksum
        data = p.encode_request("cet")
        self.assertEqual(data[:5], bytes([1, 3]) + b"cet")
        self.assertEqual(data[5], p.checksum(data[:5]))

    def test_encode_test_mode(self):
        self.assertEqual(p.encode_request(test_mode=True), b"tEsT")
        self.assertEqual(p.encode_request("test"), b"tEsT")

    def test_request_roundtrip(self):
        req = p.decode_request(p.encode_request("W.EuropeStandardTime"))
        self.assertTrue(req.valid, req.errors)
        self.assertEqual(req.zone, "W.EuropeStandardTime")

    def test_known_zone_marked_ok(self):
        for zone in ("W.EuropeStandardTime", "w. europe standard time", "cet", "GMT", ""):
            req = p.decode_request(p.encode_request(zone))
            zone_field = next(f for f in req.fields if f.name == "Zeitzone")
            self.assertTrue(zone_field.ok, zone)
            self.assertEqual(req.warnings, [], zone)

    def test_unknown_zone_warns_with_suggestion(self):
        req = p.decode_request(p.encode_request("WEuropeStandardTime"))
        zone_field = next(f for f in req.fields if f.name == "Zeitzone")
        self.assertFalse(zone_field.ok)
        self.assertTrue(req.valid)  # packet itself is well-formed
        self.assertIn("W.EuropeStandardTime", req.warnings[0])

    def test_empty_zone(self):
        req = p.decode_request(p.encode_request(""))
        self.assertTrue(req.valid)
        self.assertEqual(req.zone, "")

    def test_decode_real_server_response(self):
        # captured from time.nxtel.org for zone "cet"
        raw = bytes.fromhex("010a0832392f31312f3230323631323a31373a34387c")
        resp = p.decode_response(raw)
        self.assertTrue(resp.valid, resp.errors)
        self.assertEqual(resp.result, datetime(2026, 11, 29, 12, 17, 48))

    def test_response_roundtrip(self):
        dt = datetime(2024, 2, 29, 23, 59, 1)
        resp = p.decode_response(p.encode_response(dt))
        self.assertTrue(resp.valid)
        self.assertEqual(resp.result, dt)

    def test_bad_checksum(self):
        raw = bytearray(p.encode_response(datetime(2024, 1, 1)))
        raw[-1] ^= 0xFF
        resp = p.decode_response(bytes(raw))
        self.assertFalse(resp.valid)
        self.assertTrue(any("Prüfsumme" in e for e in resp.errors))

    def test_truncated(self):
        raw = p.encode_response(datetime(2024, 1, 1))[:10]
        self.assertFalse(p.decode_response(raw).valid)
        self.assertFalse(p.decode_response(b"").valid)

    def test_bad_version(self):
        raw = bytearray(p.encode_request("gmt"))
        raw[0] = 2
        self.assertFalse(p.decode_request(bytes(raw)).valid)

    def test_invalid_date(self):
        body = bytes([1, 10, 8]) + b"31/02/2024" + b"12:00:00"
        resp = p.decode_response(body + bytes([p.checksum(body)]))
        self.assertFalse(resp.valid)

    def test_trailing_bytes_flagged(self):
        raw = p.encode_response(datetime(2024, 1, 1)) + b"\x00"
        resp = p.decode_response(raw)
        self.assertFalse(resp.fields[-1].ok)


class _FakeServer(threading.Thread):
    """Minimal one-shot server; responds with `reply` (or closes if None)."""

    def __init__(self, reply, chunked=False):
        super().__init__(daemon=True)
        self.reply = reply
        self.chunked = chunked
        self.received = b""
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(1)
        self.port = self.sock.getsockname()[1]

    def run(self):
        conn, _ = self.sock.accept()
        with conn:
            self.received = conn.recv(1024)
            if self.reply is not None:
                if self.chunked:
                    for i in range(len(self.reply)):
                        conn.sendall(self.reply[i:i + 1])
                else:
                    conn.sendall(self.reply)
        self.sock.close()


class ClientTests(unittest.TestCase):
    def _cfg(self, port):
        return ClientConfig(host="127.0.0.1", port=port, connect_timeout=2, receive_timeout=2)

    def test_exchange_ok(self):
        dt = datetime(2025, 6, 1, 8, 30, 0)
        srv = _FakeServer(p.encode_response(dt))
        srv.start()
        ex = run_exchange(1, self._cfg(srv.port), p.encode_request("cet"))
        srv.join(2)
        self.assertTrue(ex.ok, (ex.error, ex.response and ex.response.errors))
        self.assertEqual(ex.response.result, dt)
        self.assertEqual(srv.received, p.encode_request("cet"))

    def test_exchange_chunked(self):
        dt = datetime(2025, 6, 1, 8, 30, 0)
        srv = _FakeServer(p.encode_response(dt), chunked=True)
        srv.start()
        ex = run_exchange(1, self._cfg(srv.port), p.encode_request("cet"))
        srv.join(2)
        self.assertTrue(ex.ok)

    def test_server_closes_without_reply(self):
        srv = _FakeServer(None)
        srv.start()
        ex = run_exchange(1, self._cfg(srv.port), b"\x01\x00\x00")
        srv.join(2)
        self.assertFalse(ex.ok)
        self.assertIn("ohne Antwort", ex.error)

    def test_connection_refused(self):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        ex = run_exchange(1, self._cfg(port), p.encode_request("cet"))
        self.assertFalse(ex.ok)
        self.assertIsNotNone(ex.error)


if __name__ == "__main__":
    unittest.main()
