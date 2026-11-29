"""Docker HEALTHCHECK: send a TEST request to the local server, exit 0 if the answer is valid."""

from __future__ import annotations

import socket
import sys

from .protocol import decode_response, encode_request
from .server_config import load_server_config


def check(host: str = "127.0.0.1", port: int | None = None, timeout: float = 3.0) -> tuple[bool, str]:
    if port is None:
        port = load_server_config().port
    try:
        with socket.create_connection((host, port), timeout=timeout) as s:
            s.sendall(encode_request(test_mode=True))
            data = b""
            while chunk := s.recv(64):
                data += chunk
    except OSError as e:
        return False, f"{host}:{port} nicht erreichbar: {e}"
    resp = decode_response(data)
    if not resp.valid:
        return False, "ungültige Antwort: " + "; ".join(resp.errors)
    return True, f"OK {resp.date_text} {resp.time_text}"


def main() -> int:
    ok, msg = check()
    print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
