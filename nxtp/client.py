"""nxtp test client — sends requests and shows sent/received data in detail.

Usage::

    python -m nxtp.client [--config client.ini] [--host H] [--port P] [--zone Z]
                          [--test] [--raw HEX] [--count N] [--interval S]
"""

from __future__ import annotations

import argparse
import socket
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime

from rich.rule import Rule
from rich.text import Text

from . import __version__
from .config import ClientConfig, find_config, load_config, validate
from .display import make_console, packet_panel, result_panel, summary_table
from .protocol import Request, Response, decode_request, decode_response, encode_request

EXIT_OK, EXIT_USAGE, EXIT_NETWORK, EXIT_INVALID = 0, 1, 2, 3


@dataclass
class Exchange:
    number: int
    request: Request
    started: datetime = field(default_factory=datetime.now)
    remote: str | None = None
    connect_time: float | None = None
    rtt: float | None = None
    response: Response | None = None
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None and self.response is not None and self.response.valid


def build_request(cfg: ClientConfig) -> bytes:
    if cfg.raw_hex:
        return bytes.fromhex(cfg.raw_hex)
    return encode_request(cfg.timezone, cfg.test_mode)


def receive_response(sock: socket.socket) -> bytes:
    """Read until the length given in the response header is reached or the server closes.

    A timeout after partial data returns what was received so far; a timeout
    without any data is propagated.
    """
    buf = b""
    expected = None
    while expected is None or len(buf) < expected:
        try:
            chunk = sock.recv(1024)
        except socket.timeout:
            if buf:
                break
            raise
        if not chunk:
            break  # server closed the connection
        buf += chunk
        if expected is None and len(buf) >= 3:
            expected = buf[1] + buf[2] + 4
    return buf


FAMILIES = {"4": socket.AF_INET, "6": socket.AF_INET6}


class NoAddressError(OSError):
    pass


def connect(cfg: ClientConfig) -> socket.socket:
    """Connect to the server, optionally restricted to IPv4 or IPv6."""
    if cfg.ip_version == "auto":
        return socket.create_connection((cfg.host, cfg.port), timeout=cfg.connect_timeout)
    family = FAMILIES[cfg.ip_version]
    try:
        infos = socket.getaddrinfo(cfg.host, cfg.port, family, socket.SOCK_STREAM)
    except socket.gaierror:
        hint = (" (kein AAAA-Eintrag, oder dieser Rechner hat keine IPv6-Verbindung)"
                if family == socket.AF_INET6 else " (kein A-Eintrag)")
        raise NoAddressError(f"keine IPv{cfg.ip_version}-Adresse für {cfg.host}{hint}") from None
    last: OSError | None = None
    for fam, typ, proto, _, addr in infos:
        sock = socket.socket(fam, typ, proto)
        sock.settimeout(cfg.connect_timeout)
        try:
            sock.connect(addr)
            return sock
        except OSError as e:
            sock.close()
            last = e
    raise last or NoAddressError(f"keine IPv{cfg.ip_version}-Adresse für {cfg.host}")


def _format_peer(addr: tuple) -> str:
    host, port = addr[0], addr[1]
    return f"[{host}]:{port} (IPv6)" if ":" in host else f"{host}:{port} (IPv4)"


def run_exchange(number: int, cfg: ClientConfig, payload: bytes) -> Exchange:
    ex = Exchange(number=number, request=decode_request(payload))
    try:
        t0 = time.perf_counter()
        with connect(cfg) as sock:
            t1 = time.perf_counter()
            ex.connect_time = t1 - t0
            ex.remote = _format_peer(sock.getpeername())
            sock.settimeout(cfg.receive_timeout)
            sock.sendall(payload)
            t2 = time.perf_counter()
            data = receive_response(sock)
            ex.rtt = time.perf_counter() - t2
        if not data:
            ex.error = "Server hat die Verbindung ohne Antwort geschlossen (Anfrage abgelehnt?)"
            if ex.request.warnings or ex.request.errors:
                ex.error += " → siehe Hinweise zur gesendeten Anfrage"
        ex.response = decode_response(data)
    except socket.timeout:
        ex.error = "Zeitüberschreitung"
    except NoAddressError as e:
        ex.error = str(e)
    except socket.gaierror as e:
        ex.error = f"Hostname nicht auflösbar: {e}"
    except OSError as e:
        ex.error = f"Netzwerkfehler: {e}"
    return ex


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="nxtp-client", description="Testclient für das nxtp-Zeitprotokoll")
    p.add_argument("-c", "--config", help="Pfad zur INI-Datei (Standard: client.ini)")
    p.add_argument("--host", help="Server-Hostname oder IP")
    p.add_argument("-p", "--port", type=int, help="Server-Port")
    fam = p.add_mutually_exclusive_group()
    fam.add_argument("-4", dest="ip_version", action="store_const", const="4", help="nur IPv4 verwenden")
    fam.add_argument("-6", dest="ip_version", action="store_const", const="6", help="nur IPv6 verwenden")
    p.add_argument("-z", "--zone", help="Zeitzonencode, z.B. cet, gmt, W.EuropeStandardTime")
    p.add_argument("-t", "--test", action="store_true", default=None, help="TEST-Modus senden")
    p.add_argument("--raw", help="Rohe Anfrage-Bytes als Hex (für Fehlertests)")
    p.add_argument("-n", "--count", type=int, help="Anzahl Anfragen (0 = endlos)")
    p.add_argument("-i", "--interval", type=float, help="Pause zwischen Anfragen in Sekunden")
    p.add_argument("--no-color", action="store_true", help="Farben abschalten")
    p.add_argument("--no-hex", action="store_true", help="Hex-Dump ausblenden")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p.parse_args(argv)


def apply_overrides(cfg: ClientConfig, args: argparse.Namespace) -> None:
    for name in ("host", "port", "count", "interval", "ip_version"):
        val = getattr(args, name)
        if val is not None:
            setattr(cfg, name, val)
    if args.zone is not None:
        cfg.timezone = args.zone
    if args.test:
        cfg.test_mode = True
    if args.raw is not None:
        cfg.raw_hex = args.raw
    if args.no_color:
        cfg.color = False
    if args.no_hex:
        cfg.hexdump = False


def describe_request(cfg: ClientConfig) -> str:
    if cfg.raw_hex:
        return "Rohdaten aus Konfiguration"
    if cfg.test_mode or cfg.timezone.strip().upper() == "TEST":
        return "TEST-Modus (GMT)"
    return f'Zeitzone "{cfg.timezone}"' if cfg.timezone else "Standard-Zeitzone (GMT)"


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        cfg_path = find_config(args.config)
        cfg = load_config(cfg_path)
    except (OSError, ValueError) as e:
        print(f"Fehler in der Konfiguration: {e}", file=sys.stderr)
        return EXIT_USAGE
    apply_overrides(cfg, args)
    console = make_console(cfg.color)

    errors = validate(cfg)
    if errors:
        for e in errors:
            console.print(f"[bold red]Konfigurationsfehler:[/] {e}")
        return EXIT_USAGE

    payload = build_request(cfg)
    console.print(Rule(f"[bold]nxtp-Testclient {__version__}"))
    console.print(f"Konfiguration: [cyan]{cfg.source or '(keine Datei, Standardwerte)'}[/]")
    ipv = "" if cfg.ip_version == "auto" else f" (nur IPv{cfg.ip_version})"
    console.print(f"Server:        [cyan]{cfg.host}:{cfg.port}{ipv}[/]   Anfrage: [cyan]{describe_request(cfg)}[/]")
    console.print(f"Anzahl:        [cyan]{cfg.count or 'endlos'}[/]"
                  + (f"   Intervall: [cyan]{cfg.interval} s[/]" if cfg.count != 1 else ""))

    exchanges: list[Exchange] = []
    n = 0
    try:
        while cfg.count == 0 or n < cfg.count:
            if n:
                time.sleep(cfg.interval)
            n += 1
            ex = run_exchange(n, cfg, payload)
            exchanges.append(ex)
            console.print()
            console.print(Rule(Text(f"Anfrage #{n}  ·  {ex.started:%Y-%m-%d %H:%M:%S}", style="bold"),
                               align="left"))
            console.print(packet_panel("▶ Gesendet", ex.request, cfg.hexdump, cfg.fields, "blue"))
            if ex.response is not None:
                console.print(packet_panel("◀ Empfangen", ex.response, cfg.hexdump, cfg.fields, "magenta"))
            console.print(result_panel(ex))
    except KeyboardInterrupt:
        console.print("\n[yellow]Abgebrochen.[/]")

    if len(exchanges) > 1:
        console.print()
        console.print(summary_table(exchanges))

    if any(e.error for e in exchanges):
        return EXIT_NETWORK
    if not all(e.ok for e in exchanges):
        return EXIT_INVALID
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
