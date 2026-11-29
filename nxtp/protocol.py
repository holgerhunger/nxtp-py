"""nxtp protocol v1 — encoding, decoding and field breakdown.

Shared by the test client and (later) the server.

Protocol reference: https://github.com/Threetwosevensixseven/nxtp/wiki/NXTP-Protocol

Request (client -> server)::

    [0]      version            (0x01)
    [1]      payload length N
    [2..N+1] timezone code      (ASCII, e.g. "cet", "W.EuropeStandardTime")
    [N+2]    checksum           (0x7B XOR all preceding bytes)

    Test mode: the 4 ASCII bytes "tEsT" (case-insensitive), no header/checksum.

Response (server -> client)::

    [0]      version            (0x01)
    [1]      date length D      (10)
    [2]      time length T      (8)
    [3..]    date               ("dd/MM/yyyy")
    [..]     time               ("HH:mm:ss")
    [last]   checksum           (0x7B XOR all preceding bytes)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime

from . import timezones

VERSION = 1
CHECKSUM_SEED = 123  # 0x7B
DEFAULT_PORT = 12300
TEST_PAYLOAD = b"tEsT"
DATE_FORMAT = "%d/%m/%Y"
TIME_FORMAT = "%H:%M:%S"

_DATE_RE = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")
_TIME_RE = re.compile(r"^(\d{2}):(\d{2}):(\d{2})$")


class ProtocolError(ValueError):
    """Raised when a packet cannot be decoded."""


@dataclass
class Field:
    """One field of a packet, used for the annotated display."""

    offset: int
    raw: bytes
    name: str
    value: str
    ok: bool | None = None  # None = not validated, True/False = check result


@dataclass
class Packet:
    raw: bytes
    fields: list[Field] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return not self.errors


@dataclass
class Request(Packet):
    test_mode: bool = False
    version: int | None = None
    zone: str | None = None


@dataclass
class Response(Packet):
    version: int | None = None
    date_text: str | None = None
    time_text: str | None = None
    result: datetime | None = None


def checksum(data: bytes, seed: int = CHECKSUM_SEED) -> int:
    cs = seed
    for b in data:
        cs ^= b
    return cs


def _ascii(data: bytes) -> str:
    return data.decode("ascii", errors="replace")


def is_test_request(data: bytes) -> bool:
    return len(data) == 4 and data.decode("ascii", errors="ignore").upper() == "TEST"


# --------------------------------------------------------------------------- #
# Encoding
# --------------------------------------------------------------------------- #

def encode_request(zone: str = "", test_mode: bool = False) -> bytes:
    """Build a v1 request for the given timezone code (empty = server default GMT)."""
    if test_mode or zone.strip().upper() == "TEST":
        return TEST_PAYLOAD
    payload = zone.encode("ascii")
    if len(payload) > 255:
        raise ValueError("timezone code longer than 255 bytes")
    body = bytes([VERSION, len(payload)]) + payload
    return body + bytes([checksum(body)])


def encode_response(dt: datetime) -> bytes:
    """Build a v1 response for the given (already zone-converted) local time."""
    date_b = dt.strftime(DATE_FORMAT).encode("ascii")
    time_b = dt.strftime(TIME_FORMAT).encode("ascii")
    body = bytes([VERSION, len(date_b), len(time_b)]) + date_b + time_b
    return body + bytes([checksum(body)])


# --------------------------------------------------------------------------- #
# Decoding (never raises; problems are collected in .errors)
# --------------------------------------------------------------------------- #

def decode_request(data: bytes) -> Request:
    req = Request(raw=data)
    if is_test_request(data):
        req.test_mode = True
        req.fields.append(Field(0, data, "Test-Kennung", f'"{_ascii(data)}" → TEST-Modus (GMT)', True))
        return req

    if len(data) < 1:
        req.errors.append("Leeres Paket")
        return req

    req.version = data[0]
    ver_ok = data[0] == VERSION
    req.fields.append(Field(0, data[0:1], "Version", str(data[0]), ver_ok))
    if not ver_ok:
        req.errors.append(f"Unbekannte Version {data[0]} (erwartet {VERSION})")

    if len(data) < 3:
        req.errors.append(f"Paket zu kurz ({len(data)} Bytes, mindestens 3)")
        return req

    n = data[1]
    total = n + 3
    req.fields.append(Field(1, data[1:2], "Payload-Länge", f"{n} Bytes", len(data) >= total))
    if len(data) < total:
        req.errors.append(f"Paket zu kurz: {len(data)} Bytes, Header verlangt {total}")
        return req

    payload = data[2:2 + n]
    req.zone = _ascii(payload)
    req.fields.append(_zone_field(req, payload))

    _check_checksum(req, data, total)
    _check_trailing(req, data, total)
    return req


def decode_response(data: bytes) -> Response:
    resp = Response(raw=data)
    if len(data) < 1:
        resp.errors.append("Keine Daten empfangen")
        return resp

    resp.version = data[0]
    ver_ok = data[0] == VERSION
    resp.fields.append(Field(0, data[0:1], "Version", str(data[0]), ver_ok))
    if not ver_ok:
        resp.errors.append(f"Unbekannte Version {data[0]} (erwartet {VERSION})")

    if len(data) < 4:
        resp.errors.append(f"Paket zu kurz ({len(data)} Bytes, mindestens 4)")
        return resp

    d_len, t_len = data[1], data[2]
    total = d_len + t_len + 4
    resp.fields.append(Field(1, data[1:2], "Datum-Länge", f"{d_len} Bytes", d_len == 10))
    resp.fields.append(Field(2, data[2:3], "Zeit-Länge", f"{t_len} Bytes", t_len == 8))
    if len(data) < total:
        resp.errors.append(f"Paket zu kurz: {len(data)} Bytes, Header verlangt {total}")
        return resp

    date_b = data[3:3 + d_len]
    time_b = data[3 + d_len:3 + d_len + t_len]
    resp.date_text = _ascii(date_b)
    resp.time_text = _ascii(time_b)
    date_ok = bool(_DATE_RE.match(resp.date_text))
    time_ok = bool(_TIME_RE.match(resp.time_text))
    resp.fields.append(Field(3, date_b, "Datum", f'"{resp.date_text}" (TT/MM/JJJJ)', date_ok))
    resp.fields.append(Field(3 + d_len, time_b, "Uhrzeit", f'"{resp.time_text}" (HH:MM:SS)', time_ok))
    if not date_ok:
        resp.errors.append(f"Ungültiges Datumsformat: {resp.date_text!r}")
    if not time_ok:
        resp.errors.append(f"Ungültiges Zeitformat: {resp.time_text!r}")

    _check_checksum(resp, data, total)
    _check_trailing(resp, data, total)

    if date_ok and time_ok:
        try:
            resp.result = datetime.strptime(f"{resp.date_text} {resp.time_text}",
                                            f"{DATE_FORMAT} {TIME_FORMAT}")
        except ValueError as e:
            resp.errors.append(f"Datum/Zeit außerhalb des gültigen Bereichs: {e}")
    return resp


def _zone_field(req: Request, payload: bytes) -> Field:
    """Check the zone against the list of known codes.

    An unknown code is only a warning: a server may support codes beyond the wiki list.
    """
    zone = req.zone or ""
    if not zone.strip():
        return Field(2, payload, "Zeitzone", "(leer → GMTStandardTime)", True)
    canonical = timezones.lookup(zone)
    if canonical is not None:
        alias = "" if timezones.normalize(zone) == timezones.normalize(canonical) else f" = {canonical}"
        return Field(2, payload, "Zeitzone", f'"{zone}"{alias}\n{timezones.describe(zone)}', True)
    hint = timezones.suggest(zone)
    msg = f'Unbekannter Zeitzonencode "{zone}", der Server wird die Anfrage vermutlich ablehnen'
    if hint:
        msg += " (meintest du " + " / ".join(hint) + "?)"
    req.warnings.append(msg)
    return Field(2, payload, "Zeitzone", f'"{zone}" (unbekannt)', False)


def _check_checksum(pkt: Packet, data: bytes, total: int) -> None:
    expected = checksum(data[:total - 1])
    actual = data[total - 1]
    ok = expected == actual
    pkt.fields.append(Field(total - 1, data[total - 1:total], "Prüfsumme",
                            f"0x{actual:02X} (erwartet 0x{expected:02X})", ok))
    if not ok:
        pkt.errors.append(f"Prüfsumme falsch: 0x{actual:02X}, erwartet 0x{expected:02X}")


def _check_trailing(pkt: Packet, data: bytes, total: int) -> None:
    if len(data) > total:
        extra = data[total:]
        pkt.fields.append(Field(total, extra, "Zusätzliche Bytes", f"{len(extra)} Bytes nach Paketende", False))
