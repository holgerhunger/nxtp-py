import asyncio
import unittest
from datetime import datetime, timezone

from nxtp import protocol as p
from nxtp import timezones
from nxtp.client import run_exchange
from nxtp.config import ClientConfig
from nxtp.healthcheck import check
from nxtp.server import NxtpServer, handle_request, request_complete
from nxtp.server_config import ServerConfig, load_server_config

SUMMER = datetime(2026, 7, 1, 12, 0, 0, tzinfo=timezone.utc)
WINTER = datetime(2026, 11, 29, 11, 0, 0, tzinfo=timezone.utc)


class HandleRequestTests(unittest.TestCase):
    def _time(self, zone, now, test=False):
        res = handle_request(p.encode_request(zone, test_mode=test), now)
        self.assertIsNotNone(res.response, res.reason)
        resp = p.decode_response(res.response)
        self.assertTrue(resp.valid, resp.errors)
        return resp.result

    def test_berlin_summer_and_winter(self):
        self.assertEqual(self._time("W.EuropeStandardTime", SUMMER), datetime(2026, 7, 1, 14, 0))
        self.assertEqual(self._time("W.EuropeStandardTime", WINTER), datetime(2026, 11, 29, 12, 0))

    def test_aliases(self):
        self.assertEqual(self._time("cet", WINTER), datetime(2026, 11, 29, 12, 0))
        self.assertEqual(self._time("gmt", SUMMER), datetime(2026, 7, 1, 13, 0))
        self.assertEqual(self._time("est", WINTER), datetime(2026, 11, 29, 6, 0))

    def test_empty_zone_is_uk_time(self):
        self.assertEqual(self._time("", SUMMER), datetime(2026, 7, 1, 13, 0))

    def test_test_mode_is_uk_time(self):
        self.assertEqual(self._time("", SUMMER, test=True), datetime(2026, 7, 1, 13, 0))

    def test_case_and_spaces_ignored(self):
        self.assertEqual(self._time("w. europe standard time", WINTER), datetime(2026, 11, 29, 12, 0))

    def test_fixed_offset_zones(self):
        self.assertEqual(self._time("UTC", SUMMER), datetime(2026, 7, 1, 12, 0))
        self.assertEqual(self._time("UTC+13", SUMMER), datetime(2026, 7, 2, 1, 0))

    def test_every_listed_zone_answers(self):
        for code in timezones.ZONES:
            res = handle_request(p.encode_request(code), WINTER)
            self.assertIsNotNone(res.response, code)

    def test_unknown_zone_rejected(self):
        res = handle_request(p.encode_request("WEuropeStandardTime"), WINTER)
        self.assertIsNone(res.response)
        self.assertIn("unbekannte Zeitzone", res.reason)

    def test_bad_checksum_rejected(self):
        raw = bytearray(p.encode_request("cet"))
        raw[-1] ^= 1
        self.assertIsNone(handle_request(bytes(raw), WINTER).response)

    def test_garbage_rejected(self):
        for raw in (b"\x00", b"\x02\x00\x79", b"GET / HTTP/1.0\r\n\r\n", b"\x01"):
            self.assertIsNone(handle_request(raw, WINTER).response, raw)


class RequestCompleteTests(unittest.TestCase):
    def test_cases(self):
        full = p.encode_request("cet")
        self.assertFalse(request_complete(b""))
        self.assertFalse(request_complete(full[:3]))
        self.assertTrue(request_complete(full))
        self.assertFalse(request_complete(b"tEs"))
        self.assertTrue(request_complete(b"tEsT"))
        self.assertTrue(request_complete(b"\x05"))  # wrong version: reject at once


class IPv6IntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_client_over_ipv6_loopback(self):
        try:
            server = NxtpServer(ServerConfig(host="::1", port=0, timeout=1, log_hex=False))
            await server.start()
        except OSError as e:
            self.skipTest(f"kein IPv6-Loopback: {e}")
        task = asyncio.create_task(server.serve_forever())
        try:
            cfg = ClientConfig(host="::1", port=server.port, ip_version="6", connect_timeout=2, receive_timeout=2)
            ex = await asyncio.to_thread(run_exchange, 1, cfg, p.encode_request("W.EuropeStandardTime"))
            self.assertTrue(ex.ok, ex.error)
            self.assertIn("(IPv6)", ex.remote)
        finally:
            task.cancel()
            await server.close()


class ConfigTests(unittest.TestCase):
    def test_env_overrides(self):
        cfg = load_server_config(env={"NXTP_PORT": "4000", "NXTP_LOG_HEX": "false",
                                      "NXTP_LOG_LEVEL": "DEBUG", "NXTP_TIMEOUT": "2.5"})
        self.assertEqual((cfg.port, cfg.log_hex, cfg.log_level, cfg.timeout), (4000, False, "DEBUG", 2.5))

    def test_bad_env(self):
        with self.assertRaises(ValueError):
            load_server_config(env={"NXTP_PORT": "abc"})


class ServerIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.server = NxtpServer(ServerConfig(host="127.0.0.1", port=0, timeout=1, log_hex=False))
        await self.server.start()
        self.task = asyncio.create_task(self.server.serve_forever())

    async def asyncTearDown(self):
        self.task.cancel()
        await self.server.close()

    def _client_cfg(self):
        return ClientConfig(host="127.0.0.1", port=self.server.port, connect_timeout=2, receive_timeout=2)

    async def test_client_against_server(self):
        ex = await asyncio.to_thread(run_exchange, 1, self._client_cfg(), p.encode_request("W.EuropeStandardTime"))
        self.assertTrue(ex.ok, (ex.error, ex.response and ex.response.errors))
        self.assertEqual(self.server.served, 1)

    async def test_split_request(self):
        reader, writer = await asyncio.open_connection("127.0.0.1", self.server.port)
        data = p.encode_request("cet")
        for i in range(len(data)):
            writer.write(data[i:i + 1])
            await writer.drain()
            await asyncio.sleep(0.01)
        resp = p.decode_response(await reader.read())
        writer.close()
        self.assertTrue(resp.valid)

    async def test_unknown_zone_closes_without_reply(self):
        ex = await asyncio.to_thread(run_exchange, 1, self._client_cfg(), p.encode_request("Nowhere"))
        self.assertFalse(ex.ok)
        self.assertIn("ohne Antwort", ex.error)
        self.assertEqual(self.server.rejected, 1)

    async def test_idle_client_times_out(self):
        reader, writer = await asyncio.open_connection("127.0.0.1", self.server.port)
        data = await asyncio.wait_for(reader.read(), 3)  # server closes after 1 s
        writer.close()
        self.assertEqual(data, b"")

    async def test_force_ipv4(self):
        cfg = self._client_cfg()
        cfg.ip_version = "4"
        ex = await asyncio.to_thread(run_exchange, 1, cfg, p.encode_request("cet"))
        self.assertTrue(ex.ok, ex.error)
        self.assertIn("(IPv4)", ex.remote)

    async def test_force_ipv6_without_v6_address(self):
        cfg = self._client_cfg()  # host is 127.0.0.1: no IPv6 address possible
        cfg.ip_version = "6"
        ex = await asyncio.to_thread(run_exchange, 1, cfg, p.encode_request("cet"))
        self.assertFalse(ex.ok)
        self.assertIn("IPv6", ex.error)

    async def test_healthcheck(self):
        ok, msg = await asyncio.to_thread(check, "127.0.0.1", self.server.port)
        self.assertTrue(ok, msg)


if __name__ == "__main__":
    unittest.main()
