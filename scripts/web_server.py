"""Server lokal: sajikan web/dist dan API /api/generate dalam satu port.

Jalankan setelah build frontend:
    .venv/bin/python scripts/web_server.py
"""

from __future__ import annotations

import argparse
import mimetypes
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from flashcard.web import (  # noqa: E402
    MAX_BODY_BYTES,
    get_client_ip,
    handle_http_request,
    load_env,
    reset_default_limiter,
)

DIST = ROOT / "web" / "dist"

CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "font-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; "
    "frame-ancestors 'none'"
)

SECURITY_HEADERS = {
    "Content-Security-Policy": CSP,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


def _safe_path(url_path: str) -> Path | None:
    relative = url_path.lstrip("/") or "index.html"
    candidate = (DIST / relative).resolve()
    try:
        candidate.relative_to(DIST.resolve())
    except ValueError:
        return None
    return candidate


class LocalHandler(BaseHTTPRequestHandler):
    server_version = "FlashcardGeneratorLocal/0.1"

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        if "--quiet" not in sys.argv:
            super().log_message(format, *args)

    def _send(
        self,
        status: int,
        headers: dict[str, str],
        body: bytes,
        *,
        head_only: bool = False,
    ) -> None:
        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if not head_only:
            try:
                self.wfile.write(body)
            except BrokenPipeError:
                pass

    def _handle_api(self, *, head_only: bool = False) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0") or 0)
        except ValueError:
            length = 0
        length = max(0, length)
        body = self.rfile.read(min(length, MAX_BODY_BYTES)) if length else b""
        if length > MAX_BODY_BYTES:
            body = b"x" * (MAX_BODY_BYTES + 1)
        headers = {key.lower(): value for key, value in self.headers.items()}
        ip = get_client_ip(headers, self.client_address[0])
        status, response_headers, payload = handle_http_request(
            self.command,
            self.path,
            headers,
            body,
            client_ip=ip,
        )
        merged = dict(SECURITY_HEADERS)
        merged.update(response_headers)
        self._send(status, merged, payload, head_only=head_only)

    def _serve_static(self, *, head_only: bool = False) -> None:
        raw_path = self.path.split("?", 1)[0]
        try:
            from urllib.parse import unquote

            url_path = unquote(raw_path)
        except Exception:  # noqa: BLE001
            url_path = raw_path
        candidate = _safe_path(url_path)
        if candidate is None:
            self._send(400, {"Content-Type": "text/plain"}, b"Bad request")
            return
        if candidate.is_dir():
            candidate = candidate / "index.html"
        if not candidate.is_file():
            if "." not in candidate.name:
                candidate = DIST / "index.html"
            if not candidate.is_file():
                self._send(404, {"Content-Type": "text/plain"}, b"Not found")
                return
        try:
            data = candidate.read_bytes()
        except OSError:
            self._send(500, {"Content-Type": "text/plain; charset=utf-8"}, b"Gagal membaca file.")
            return

        content_type = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type in (
            "application/javascript",
            "application/json",
            "image/svg+xml",
        ):
            content_type += "; charset=utf-8"
        headers = dict(SECURITY_HEADERS)
        headers["Content-Type"] = content_type
        relative = candidate.resolve().relative_to(DIST.resolve()).as_posix()
        if relative.startswith("assets/"):
            headers["Cache-Control"] = "public, max-age=31536000, immutable"
        else:
            headers["Cache-Control"] = "no-cache"
        self._send(200, headers, data, head_only=head_only)

    def do_POST(self) -> None:  # noqa: N802
        self._handle_api()

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path.startswith("/api"):
            self._handle_api()
            return
        self._serve_static()

    def do_HEAD(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path.startswith("/api"):
            self._handle_api(head_only=True)
            return
        self._serve_static(head_only=True)

    def do_PUT(self) -> None:  # noqa: N802
        self._handle_api()

    def do_DELETE(self) -> None:  # noqa: N802
        self._handle_api()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="web_server",
        description="Server lokal untuk web Flashcard Generator (static + API).",
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8788)
    parser.add_argument("-q", "--quiet", action="store_true")
    args = parser.parse_args(argv)

    if not (DIST / "index.html").is_file():
        print(
            "[x] web/dist belum ada. Jalankan dulu: npm --prefix web run build",
            file=sys.stderr,
        )
        return 1

    load_env()
    reset_default_limiter()
    server = ThreadingHTTPServer((args.host, args.port), LocalHandler)
    url = f"http://{args.host}:{args.port}"
    print(f"[i] Flashcard Generator web berjalan di {url} (Ctrl+C untuk berhenti)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[i] Server dihentikan.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
