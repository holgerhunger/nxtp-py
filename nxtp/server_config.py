"""Configuration of the nxtp server: INI file, overridable by environment variables.

Precedence: command line > environment (NXTP_*) > server.ini > defaults.
Environment variables make the Docker container configurable without a mounted file.
"""

from __future__ import annotations

import configparser
import os
from dataclasses import dataclass
from pathlib import Path

from .config import find_config
from .protocol import DEFAULT_PORT

DEFAULT_SERVER_CONFIG = "server.ini"

# env var -> (section, key, type)
ENV_MAP = {
    "NXTP_HOST": ("server", "host", str),
    "NXTP_PORT": ("server", "port", int),
    "NXTP_TIMEOUT": ("server", "timeout", float),
    "NXTP_MAX_CONNECTIONS": ("server", "max_connections", int),
    "NXTP_LOG_LEVEL": ("log", "level", str),
    "NXTP_LOG_HEX": ("log", "hex", bool),
}

_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off"}


@dataclass
class ServerConfig:
    host: str = "0.0.0.0"
    port: int = DEFAULT_PORT
    timeout: float = 5.0          # max. seconds per connection (receive + send)
    max_connections: int = 100    # concurrent connections; more are closed immediately
    log_level: str = "INFO"
    log_hex: bool = True
    source: Path | None = None


def _to_bool(value: str) -> bool:
    v = value.strip().lower()
    if v in _TRUE:
        return True
    if v in _FALSE:
        return False
    raise ValueError(f"kein Wahrheitswert: {value!r}")


def load_server_config(explicit: str | None = None, env: dict[str, str] | None = None) -> ServerConfig:
    env = os.environ if env is None else env
    cfg = ServerConfig()
    path = find_config(explicit or env.get("NXTP_CONFIG"), DEFAULT_SERVER_CONFIG)
    if path is not None:
        cp = configparser.ConfigParser(inline_comment_prefixes=(";", "#"))
        with open(path, encoding="utf-8") as f:
            cp.read_file(f)
        cfg.source = path
        cfg.host = cp.get("server", "host", fallback=cfg.host).strip()
        cfg.port = cp.getint("server", "port", fallback=cfg.port)
        cfg.timeout = cp.getfloat("server", "timeout", fallback=cfg.timeout)
        cfg.max_connections = cp.getint("server", "max_connections", fallback=cfg.max_connections)
        cfg.log_level = cp.get("log", "level", fallback=cfg.log_level).strip()
        cfg.log_hex = cp.getboolean("log", "hex", fallback=cfg.log_hex)

    for var, (_, key, typ) in ENV_MAP.items():
        raw = env.get(var)
        if raw is None or raw.strip() == "":
            continue
        try:
            value = _to_bool(raw) if typ is bool else typ(raw.strip())
        except ValueError as e:
            raise ValueError(f"{var}: {e}") from None
        setattr(cfg, "log_" + key if var.startswith("NXTP_LOG_") else key, value)
    return cfg


def validate_server_config(cfg: ServerConfig) -> list[str]:
    errors = []
    if not 0 < cfg.port <= 65535:
        errors.append(f"port ungültig: {cfg.port}")
    if cfg.timeout <= 0:
        errors.append("timeout muss > 0 sein")
    if cfg.max_connections < 1:
        errors.append("max_connections muss >= 1 sein")
    if cfg.log_level.upper() not in {"DEBUG", "INFO", "WARNING", "ERROR"}:
        errors.append(f"log.level ungültig: {cfg.log_level}")
    return errors
