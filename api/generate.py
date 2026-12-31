"""Serverless function Vercel: POST /api/generate."""

from __future__ import annotations

import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from flashcard.web import MAX_BODY_BYTES, get_client_ip, handle_http_request, load_env  # noqa: E402

load_env()


class handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _handle(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0") or 0)
        except ValueError:
            length = 0
        length = max(0, length)
        body = self.rfile.read(min(length, MAX_BODY_BYTES)) if length else b""
        if length > MAX_BODY_BYTES:
            body = b"x" * (MAX_BODY_BYTES + 1)

        headers = {key.lower(): value for key, value in self.headers.items()}
        fallback_ip = "unknown"
        try:
            fallback_ip = self.client_address[0]
        except (AttributeError, IndexError, TypeError):
            pass

        status, response_headers, payload = handle_http_request(
            self.command,
            self.path,
            headers,
            body,
            client_ip=get_client_ip(headers, fallback_ip),
        )
        self.send_response(status)
        for key, value in response_headers.items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)

    def do_POST(self) -> None:  # noqa: N802
        self._handle()

    def do_GET(self) -> None:  # noqa: N802
        self._handle()

    def do_HEAD(self) -> None:  # noqa: N802
        self._handle()

    def do_PUT(self) -> None:  # noqa: N802
        self._handle()

    def do_DELETE(self) -> None:  # noqa: N802
        self._handle()
