"""nxtp server (asyncio, raw TCP).

Behaviour follows the reference server (Threetwosevensixseven/nxtp, NxtpServer):
read one request, answer with the local time in the requested zone, close.
Invalid requests and unknown zones are answered by closing the connection
without a reply.

Usage::

    python -m nxtp.server [--config server.ini] [--host H] [--port P] [--list-zones]
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import signal
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from . import __version__, timezones
from .protocol import (VERSION, decode_request, encode_response, is_test_request)
from .server_config import ServerConfig, load_server_config, validate_server_config

log = logging.getLogger("nxtp.server")

MAX_REQUEST_SIZE = 260  # 1 + 1 + 255 + 1, plus a little slack
TEST_ZONE = "GMTStandardTime"


@dataclass
class Result:
    response: bytes | None
    zone: str | None = None       # canonical code
    iana: str | None = None
    local_time: datetime | None = None
    reason: str | None = None     # why the request was rejected


def handle_request(data: bytes, now_utc: datetime | None = None) -> Result:
    """Turn one request into a response. Pure function, no I/O."""
    now_utc = now_utc or datetime.now(timezone.utc)
    req = decode_request(data)
    if not req.valid:
        return Result(None, reason="; ".join(req.errors))
    code = TEST_ZONE if req.test_mode else timezones.lookup(req.zone or "")
    iana = timezones.IANA.get(code) if code else None
    if iana is None:
        return Result(None, reason=f'unbekannte Zeitzone "{req.zone}"')
    local = now_utc.astimezone(ZoneInfo(iana))
    return Result(encode_response(local), zone=code, iana=iana, local_time=local)


def request_complete(buf: bytes) -> bool:
    """True once `buf` holds a full request (or enough to reject it)."""
    if not buf:
        return False
    if len(buf) >= MAX_REQUEST_SIZE:
        return True
    if buf[:1] in (b"t", b"T"):          # possible "tEsT"
        return len(buf) >= 4
    if buf[0] != VERSION:
        return True                       # will be rejected
    return len(buf) >= 2 and len(buf) >= buf[1] + 3


def _hex(data: bytes) -> str:
    return data.hex(" ").upper() if data else "(leer)"


class NxtpServer:
    def __init__(self, cfg: ServerConfig):
        self.cfg = cfg
        self.active = 0
        self.served = 0
        self.rejected = 0
        self._server: asyncio.base_events.Server | None = None

    async def start(self) -> None:
        self._server = await asyncio.start_server(self._on_connect, self.cfg.host, self.cfg.port)
        addrs = ", ".join(f"{s.getsockname()[0]}:{s.getsockname()[1]}" for s in self._server.sockets)
        log.info("nxtp-Server %s lauscht auf %s (Timeout %.1f s, max. %d Verbindungen)",
                 __version__, addrs, self.cfg.timeout, self.cfg.max_connections)

    @property
    def port(self) -> int:
        assert self._server is not None
        return self._server.sockets[0].getsockname()[1]

    async def serve_forever(self) -> None:
        assert self._server is not None
        async with self._server:
            await self._server.serve_forever()

    async def close(self) -> None:
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
        log.info("Server beendet — beantwortet: %d, abgelehnt: %d", self.served, self.rejected)

    async def _on_connect(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        peer = writer.get_extra_info("peername")
        peer_s = f"{peer[0]}:{peer[1]}" if peer else "?"
        if self.active >= self.cfg.max_connections:
            log.warning("%-22s abgewiesen: zu viele Verbindungen (%d)", peer_s, self.active)
            writer.close()
            return
        self.active += 1
        try:
            await asyncio.wait_for(self._exchange(peer_s, reader, writer), self.cfg.timeout)
        except asyncio.TimeoutError:
            self.rejected += 1
            log.info("%-22s Zeitüberschreitung nach %.1f s", peer_s, self.cfg.timeout)
        except (ConnectionError, OSError) as e:
            self.rejected += 1
            log.info("%-22s Verbindungsfehler: %s", peer_s, e)
        finally:
            self.active -= 1
            writer.close()
            try:
                await writer.wait_closed()
            except (ConnectionError, OSError):
                pass

    async def _exchange(self, peer: str, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        t0 = time.perf_counter()
        buf = b""
        while not request_complete(buf):
            chunk = await reader.read(MAX_REQUEST_SIZE)
            if not chunk:
                break
            buf += chunk
        if not buf:
            self.rejected += 1
            log.info("%-22s Verbindung ohne Daten geschlossen", peer)
            return

        result = handle_request(buf)
        if result.response is None:
            self.rejected += 1
            log.info("%-22s ABGELEHNT %s", peer, result.reason)
            if self.cfg.log_hex:
                log.info("%-22s   ◀ empfangen %s", peer, _hex(buf))
            return

        writer.write(result.response)
        await writer.drain()
        self.served += 1
        ms = (time.perf_counter() - t0) * 1000
        test = is_test_request(buf)
        # TEST requests from loopback are the Docker healthcheck: keep them out of INFO logs
        level = logging.DEBUG if test and peer.startswith(("127.0.0.1:", "::1:")) else logging.INFO
        log.log(level, "%-22s %s → %s  %s  (%.1f ms)", peer, "TEST" if test else result.zone, result.iana,
                result.local_time.strftime("%d/%m/%Y %H:%M:%S %Z"), ms)
        if self.cfg.log_hex:
            log.log(level, "%-22s   ◀ empfangen %s", peer, _hex(buf))
            log.log(level, "%-22s   ▶ gesendet  %s", peer, _hex(result.response))


def list_zones() -> None:
    width = max(len(c) for c in timezones.ZONES)
    for code, (desc, dst) in timezones.ZONES.items():
        print(f"{code:<{width}}  {timezones.IANA[code]:<32} {'DST' if dst else '   '}  {desc}")


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="nxtp-server", description="nxtp-Zeitserver")
    p.add_argument("-c", "--config", help="Pfad zur INI-Datei (Standard: server.ini)")
    p.add_argument("--host", help="Bind-Adresse (Standard 0.0.0.0)")
    p.add_argument("-p", "--port", type=int, help="TCP-Port (Standard 12300)")
    p.add_argument("-z", "--list-zones", action="store_true", help="Unterstützte Zeitzonencodes ausgeben")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p.parse_args(argv)


async def _run(cfg: ServerConfig) -> None:
    server = NxtpServer(cfg)
    await server.start()
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, stop.set)
        except (NotImplementedError, AttributeError):
            pass  # Windows: Ctrl+C raises KeyboardInterrupt instead
    serve = asyncio.create_task(server.serve_forever())
    try:
        await stop.wait()
    finally:
        serve.cancel()
        await server.close()


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.list_zones:
        list_zones()
        return 0
    try:
        cfg = load_server_config(args.config)
    except (OSError, ValueError) as e:
        print(f"Fehler in der Konfiguration: {e}", file=sys.stderr)
        return 1
    if args.host:
        cfg.host = args.host
    if args.port is not None:
        cfg.port = args.port
    errors = validate_server_config(cfg)
    if errors:
        for e in errors:
            print(f"Konfigurationsfehler: {e}", file=sys.stderr)
        return 1

    logging.basicConfig(level=cfg.log_level.upper(), stream=sys.stdout,
                        format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    log.info("Konfiguration: %s", cfg.source or "(keine Datei, Standardwerte/Umgebung)")
    try:
        asyncio.run(_run(cfg))
    except KeyboardInterrupt:
        pass
    except OSError as e:
        log.error("Server konnte nicht starten: %s", e)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
