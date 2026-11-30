#!/usr/bin/env python3
"""HTTP -> musegadget socket bridge, for inside the Muse Gadget add-on.

Why this exists: on Home Assistant OS the gadget service runs in its own
add-on container, so HA core cannot see the unix socket at
/run/musegadget/musegadget.sock. This tiny listener runs next to the
service, accepts the same JSON payload over HTTP from HA core on the
add-on network, and forwards it to the socket unchanged.

    POST /send   {"message": "...", "session_id": "ha-panel"}
      -> 200 {"ok": true} once the musegadget service confirms delivery

Standard library only. Run: python3 muse_socket_bridge.py [port]
Default port 8765. Bind is 0.0.0.0 inside the add-on container; the add-on
network is private to the HA host. Do not publish this port to the LAN.

Authentication: callers must send an X-Bridge-Secret header matching the
shared secret, read from $MUSE_BRIDGE_SECRET or the file named by
$MUSE_BRIDGE_SECRET_FILE (default /tmp/muse_bridge_secret). If no secret
is configured the bridge refuses every request (fail closed).
"""

import hmac
import json
import os
import socket
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

SOCKET_PATH = "/run/musegadget/musegadget.sock"


def load_secret() -> str | None:
    secret = os.environ.get("MUSE_BRIDGE_SECRET")
    if secret:
        return secret.strip()
    path = os.environ.get("MUSE_BRIDGE_SECRET_FILE", "/tmp/muse_bridge_secret")
    try:
        with open(path) as fh:
            return fh.read().strip() or None
    except OSError:
        return None


EXPECTED_SECRET = load_secret()


def forward(payload: dict) -> dict:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        sock.settimeout(90)
        sock.connect(SOCKET_PATH)
        sock.sendall(json.dumps(payload).encode() + b"\n")
        return json.loads(sock.makefile("rb").readline())


class Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802 - http.server API
        if self.path != "/send":
            self._reply(404, {"ok": False, "error": "unknown path"})
            return
        if EXPECTED_SECRET is None:
            self._reply(503, {"ok": False, "error": "bridge secret not configured"})
            return
        sent = self.headers.get("X-Bridge-Secret", "")
        if not hmac.compare_digest(sent, EXPECTED_SECRET):
            self._reply(403, {"ok": False, "error": "bad bridge secret"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length))
            result = forward(payload)
            self._reply(200, result)
        except (OSError, ValueError) as err:
            self._reply(502, {"ok": False, "error": str(err)})

    def _reply(self, status: int, body: dict) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_args) -> None:
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    HTTPServer(("0.0.0.0", port), Handler).serve_forever()
