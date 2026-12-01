"""Loading of the INI configuration for the nxtp test client."""

from __future__ import annotations

import configparser
from dataclasses import dataclass
from pathlib import Path

from .protocol import DEFAULT_PORT

DEFAULT_CONFIG_NAME = "client.ini"


@dataclass
class ClientConfig:
    host: str = "nxtp.softmill.de"
    port: int = DEFAULT_PORT
    connect_timeout: float = 5.0
    receive_timeout: float = 5.0
    ip_version: str = "auto"   # auto, 4 or 6
    timezone: str = ""
    test_mode: bool = False
    raw_hex: str = ""
    count: int = 1
    interval: float = 1.0
    hexdump: bool = True
    fields: bool = True
    color: bool = True
    source: Path | None = None


def find_config(explicit: str | None, name: str = DEFAULT_CONFIG_NAME) -> Path | None:
    """Explicit path, else `name` in the current directory, else next to the project."""
    if explicit:
        p = Path(explicit)
        if not p.is_file():
            raise FileNotFoundError(f"Konfigurationsdatei nicht gefunden: {p}")
        return p
    for candidate in (Path.cwd() / name,
                      Path(__file__).resolve().parent.parent / name):
        if candidate.is_file():
            return candidate
    return None


def load_config(path: Path | None) -> ClientConfig:
    cfg = ClientConfig()
    if path is None:
        return cfg
    cp = configparser.ConfigParser(inline_comment_prefixes=(";", "#"))
    with open(path, encoding="utf-8") as f:
        cp.read_file(f)

    cfg.source = path
    cfg.host = cp.get("server", "host", fallback=cfg.host).strip()
    cfg.port = cp.getint("server", "port", fallback=cfg.port)
    cfg.connect_timeout = cp.getfloat("server", "connect_timeout", fallback=cfg.connect_timeout)
    cfg.receive_timeout = cp.getfloat("server", "receive_timeout", fallback=cfg.receive_timeout)
    cfg.ip_version = cp.get("server", "ip_version", fallback=cfg.ip_version).strip().lower()

    cfg.timezone = cp.get("request", "timezone", fallback=cfg.timezone).strip()
    cfg.test_mode = cp.getboolean("request", "test_mode", fallback=cfg.test_mode)
    cfg.raw_hex = cp.get("request", "raw_hex", fallback=cfg.raw_hex).strip()

    cfg.count = cp.getint("run", "count", fallback=cfg.count)
    cfg.interval = cp.getfloat("run", "interval", fallback=cfg.interval)

    cfg.hexdump = cp.getboolean("display", "hexdump", fallback=cfg.hexdump)
    cfg.fields = cp.getboolean("display", "fields", fallback=cfg.fields)
    cfg.color = cp.getboolean("display", "color", fallback=cfg.color)
    return cfg


def validate(cfg: ClientConfig) -> list[str]:
    errors = []
    if not cfg.host:
        errors.append("server.host ist leer")
    if not 0 < cfg.port <= 65535:
        errors.append(f"server.port ungültig: {cfg.port}")
    if cfg.ip_version not in ("auto", "4", "6"):
        errors.append(f"server.ip_version muss auto, 4 oder 6 sein: {cfg.ip_version!r}")
    if cfg.connect_timeout <= 0 or cfg.receive_timeout <= 0:
        errors.append("Timeouts müssen > 0 sein")
    if cfg.count < 0:
        errors.append("run.count muss >= 0 sein (0 = endlos)")
    if cfg.interval < 0:
        errors.append("run.interval muss >= 0 sein")
    if cfg.raw_hex:
        try:
            bytes.fromhex(cfg.raw_hex)
        except ValueError:
            errors.append(f"request.raw_hex ist kein gültiger Hex-String: {cfg.raw_hex!r}")
    try:
        cfg.timezone.encode("ascii")
    except UnicodeEncodeError:
        errors.append("request.timezone darf nur ASCII-Zeichen enthalten")
    return errors
