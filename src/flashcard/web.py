"""Backend web Flashcard Generator: validasi, sensor rahasia, rate limit, HTTP."""

from __future__ import annotations

import json
import os
import re
import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Mapping

from dotenv import load_dotenv

from .gemini import (
    FlashcardError,
    MissingAPIKeyError,
    QuotaExceededError,
    generate_deck,
)
from .loaders import MAX_TEXT_CHARS, InputError, load_text
from .prompts import DEFAULT_MODEL, QUALITY_MODEL, SUPPORTED_LANGS
from .renderers import RenderError, render_deck
from .schema import MODES

MAX_NOTES_CHARS = MAX_TEXT_CHARS
MAX_INPUT_CHARS = 50_000
MAX_TAG_CHARS = 50
MAX_BODY_BYTES = 128 * 1024
MIN_COUNT = 1
MAX_COUNT = 20
ALLOWED_MODELS = (DEFAULT_MODEL, QUALITY_MODEL)

DEFAULT_PER_IP_LIMIT = 6
DEFAULT_WINDOW_SECONDS = 60
DEFAULT_DAILY_LIMIT = 80

WIB = timezone(timedelta(hours=7))
PROJECT_ROOT = Path(__file__).resolve().parents[2]
REDACTED = "[REDACTED]"

_JSON_HEADERS = {
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
}

_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)\bAIza[0-9A-Za-z_-]{20,}\b"),
    re.compile(r"(?i)\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"(?i)\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b"),
    re.compile(r"(?i)\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"(?i)\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(
        r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"
    ),
)
_AUTH_HEADER_RE = re.compile(
    r"(?i)\b(authorization\s*:\s*bearer\s+)[A-Za-z0-9._~+/=-]{8,}"
)
_KV_RE = re.compile(
    r"(?i)\b(password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key)"
    r"(\s*[:=]\s*)(?!\[REDACTED\])(\"[^\"]{4,}\"|'[^']{4,}'|[^\s,;]{8,})"
)


def redact_secrets(text: str) -> tuple[str, int]:
    """Samarkan pola token/password yang umum sebelum catatan dikirim ke Gemini."""
    total = 0
    cleaned = text
    for pattern in _SECRET_PATTERNS:
        cleaned, count = pattern.subn(REDACTED, cleaned)
        total += count
    cleaned, count = _AUTH_HEADER_RE.subn(
        lambda match: match.group(1) + REDACTED, cleaned
    )
    total += count
    cleaned, count = _KV_RE.subn(
        lambda match: f"{match.group(1)}{match.group(2)}{REDACTED}", cleaned
    )
    total += count
    return cleaned, total


class RateLimiter:
    """Batas best-effort per IP dan per hari (in-memory, per instance)."""

    def __init__(
        self,
        *,
        per_ip_limit: int = DEFAULT_PER_IP_LIMIT,
        window_seconds: int = DEFAULT_WINDOW_SECONDS,
        daily_limit: int = DEFAULT_DAILY_LIMIT,
        now_fn: Callable[[], float] = time.time,
    ) -> None:
        self.per_ip_limit = per_ip_limit
        self.window_seconds = window_seconds
        self.daily_limit = daily_limit
        self._now = now_fn
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = {}
        self._day = ""
        self._day_count = 0

    def _today(self, now: float) -> str:
        return datetime.fromtimestamp(now, WIB).date().isoformat()

    def check(self, ip: str, now: float | None = None) -> tuple[bool, str | None]:
        """Kembalikan (boleh?, kode_error). Menambah hitungan jika boleh."""
        current = self._now() if now is None else now
        today = self._today(current)
        with self._lock:
            if self._day != today:
                self._day = today
                self._day_count = 0
            if self._day_count >= self.daily_limit:
                return False, "daily_limit"
            hits = self._hits.get(ip)
            if hits is None:
                hits = deque()
                self._hits[ip] = hits
            cutoff = current - self.window_seconds
            while hits and hits[0] <= cutoff:
                hits.popleft()
            if len(hits) >= self.per_ip_limit:
                return False, "rate_limited"
            hits.append(current)
            self._day_count += 1
        return True, None


_default_limiter: RateLimiter | None = None
_default_limiter_lock = threading.Lock()


def get_default_limiter() -> RateLimiter:
    global _default_limiter
    if _default_limiter is None:
        with _default_limiter_lock:
            if _default_limiter is None:
                _default_limiter = RateLimiter()
    return _default_limiter


def reset_default_limiter() -> None:
    """Untuk test: buang limiter global agar tiap test terisolasi."""
    global _default_limiter
    with _default_limiter_lock:
        _default_limiter = None


@dataclass(frozen=True)
class ValidatedRequest:
    notes: str
    mode: str
    count: int
    lang: str
    tag: str | None
    model: str
    redactions: int
    truncated: bool
    original_chars: int


def load_env() -> None:
    """Muat .env lokal (environment asli selalu menang)."""
    cwd = Path.cwd()
    load_dotenv(cwd / ".env", override=False)
    if PROJECT_ROOT != cwd:
        load_dotenv(PROJECT_ROOT / ".env", override=False)


def _error_json(
    status: int, code: str, message: str, field: str | None = None
) -> tuple[int, dict[str, Any]]:
    error: dict[str, Any] = {"code": code, "message": message}
    if field is not None:
        error["field"] = field
    return status, {"ok": False, "error": error}


def _format_limit(number: int) -> str:
    return f"{number:,}".replace(",", ".")


def validate_payload(
    payload: Any,
) -> tuple[ValidatedRequest | None, tuple[int, dict[str, Any]] | None]:
    """Validasi payload JSON, normalisasi, potong, dan sensor rahasia."""
    if not isinstance(payload, dict):
        return None, _error_json(400, "invalid_input", "Format permintaan tidak valid.")

    raw_notes = payload.get("notes")
    if not isinstance(raw_notes, str) or not raw_notes.strip():
        return None, _error_json(
            400, "invalid_input", "Catatan wajib diisi.", field="notes"
        )
    if len(raw_notes) > MAX_INPUT_CHARS:
        return None, _error_json(
            400,
            "too_large",
            "Catatan terlalu panjang (maksimal "
            f"{_format_limit(MAX_INPUT_CHARS)} karakter).",
            field="notes",
        )

    mode = payload.get("mode", "flashcard")
    if not isinstance(mode, str) or mode not in MODES:
        return None, _error_json(
            400, "invalid_input", "Mode tidak didukung.", field="mode"
        )

    count = payload.get("count", 8)
    if isinstance(count, bool) or not isinstance(count, int):
        return None, _error_json(
            400,
            "invalid_input",
            "Jumlah harus berupa angka bulat.",
            field="count",
        )
    if not MIN_COUNT <= count <= MAX_COUNT:
        return None, _error_json(
            400,
            "invalid_input",
            f"Jumlah harus antara {MIN_COUNT} dan {MAX_COUNT}.",
            field="count",
        )

    lang = payload.get("lang", "id")
    if not isinstance(lang, str) or lang not in SUPPORTED_LANGS:
        return None, _error_json(
            400, "invalid_input", "Bahasa tidak didukung.", field="lang"
        )

    model = payload.get("model") or DEFAULT_MODEL
    if not isinstance(model, str) or model not in ALLOWED_MODELS:
        return None, _error_json(
            400, "invalid_input", "Model tidak didukung.", field="model"
        )

    tag_raw = payload.get("tag")
    tag: str | None = None
    if tag_raw is not None:
        if not isinstance(tag_raw, str):
            return None, _error_json(
                400, "invalid_input", "Tag harus berupa teks.", field="tag"
            )
        tag = tag_raw.strip() or None
        if tag is not None and len(tag) > MAX_TAG_CHARS:
            return None, _error_json(
                400,
                "invalid_input",
                f"Tag maksimal {MAX_TAG_CHARS} karakter.",
                field="tag",
            )

    original_chars = len(raw_notes)
    try:
        loaded = load_text(raw_notes, max_chars=MAX_NOTES_CHARS)
    except InputError as exc:
        return None, _error_json(400, "invalid_input", str(exc), field="notes")

    redacted, redactions = redact_secrets(loaded.text)
    if not redacted.strip():
        return None, _error_json(
            400, "invalid_input", "Catatan kosong setelah dibersihkan.", field="notes"
        )

    expected_len = len(
        raw_notes.replace("\r\n", "\n").replace("\r", "\n").strip()
    )
    truncated = expected_len > len(loaded.text)

    return (
        ValidatedRequest(
            notes=redacted.strip(),
            mode=mode,
            count=count,
            lang=lang,
            tag=tag,
            model=model,
            redactions=redactions,
            truncated=truncated,
            original_chars=original_chars,
        ),
        None,
    )


def build_exports(deck: Any, *, mode: str, lang: str) -> dict[str, str]:
    """Render semua format yang didukung mode (pakai renderer CLI)."""
    formats = ("md", "json") if mode == "both" else ("md", "json", "csv", "tsv")
    exports: dict[str, str] = {}
    for fmt in formats:
        try:
            exports[fmt] = render_deck(deck, mode=mode, fmt=fmt, lang=lang)
        except (RenderError, ValueError):
            continue
    return exports


def _web_error(exc: FlashcardError) -> tuple[int, dict[str, Any]]:
    message = str(exc)
    lower = message.lower()
    if "api key" in lower or "akses ke gemini ditolak" in lower:
        return _error_json(
            503,
            "service_unavailable",
            "Layanan Gemini sedang tidak bisa diakses. Coba lagi nanti.",
        )
    if "(429)" in message or "terlalu banyak permintaan" in lower:
        return _error_json(
            429,
            "upstream_rate_limited",
            "Gemini sedang membatasi permintaan. Tunggu sebentar lalu coba lagi.",
        )
    return _error_json(
        502,
        "upstream_error",
        "Gagal memproses permintaan ke Gemini. Coba lagi sebentar lagi.",
    )


def handle_generate_request(
    payload: Any,
    *,
    client_ip: str = "unknown",
    client: Any | None = None,
    limiter: RateLimiter | None = None,
    sleep: Callable[[float], Any] = time.sleep,
) -> tuple[int, dict[str, Any]]:
    """Proses satu permintaan pembuatan dek (tanpa lapisan HTTP)."""
    validated, failure = validate_payload(payload)
    if failure is not None:
        return failure
    assert validated is not None

    active_limiter = limiter if limiter is not None else get_default_limiter()
    allowed, limit_code = active_limiter.check(client_ip)
    if not allowed:
        if limit_code == "daily_limit":
            return _error_json(
                429,
                "daily_limit",
                "Kuota demo harian situs ini sudah habis. Coba lagi besok, atau "
                "jalankan versi CLI dengan API key kamu sendiri.",
            )
        return _error_json(
            429,
            "rate_limited",
            "Terlalu banyak permintaan dari jaringan ini. Tunggu sebentar lalu "
            "coba lagi.",
        )

    try:
        deck = generate_deck(
            mode=validated.mode,
            count=validated.count,
            notes=validated.notes,
            lang=validated.lang,
            tag=validated.tag,
            model=validated.model,
            client=client,
            sleep=sleep,
        )
    except MissingAPIKeyError:
        return _error_json(
            503,
            "not_configured",
            "Layanan belum dikonfigurasi: kunci API Gemini belum diatur di server.",
        )
    except QuotaExceededError:
        return _error_json(
            429,
            "quota_exceeded",
            "Kuota harian Gemini untuk mode ini sudah habis. Coba lagi setelah "
            "pukul 15.00 WIB atau pilih mode Cepat.",
        )
    except FlashcardError as exc:
        return _web_error(exc)
    except Exception:  # noqa: BLE001 - jangan bocorkan detail internal
        return _error_json(
            500,
            "internal_error",
            "Terjadi kesalahan di server. Coba lagi sebentar lagi.",
        )

    exports = build_exports(deck, mode=validated.mode, lang=validated.lang)
    if "md" not in exports:
        return _error_json(
            502,
            "upstream_error",
            "Hasil Gemini tidak bisa disusun menjadi dek. Coba lagi sebentar lagi.",
        )

    requested_cards = validated.count if validated.mode in ("flashcard", "both") else 0
    requested_quiz = validated.count if validated.mode in ("quiz", "both") else 0
    shortfall = len(deck.flashcards) < requested_cards or len(deck.quiz) < requested_quiz

    return 200, {
        "ok": True,
        "result": deck.model_dump(),
        "exports": exports,
        "meta": {
            "mode": validated.mode,
            "lang": validated.lang,
            "model": validated.model,
            "requested_count": validated.count,
            "flashcard_count": len(deck.flashcards),
            "quiz_count": len(deck.quiz),
            "redactions": validated.redactions,
            "truncated": validated.truncated,
            "original_chars": validated.original_chars,
            "sent_chars": len(validated.notes),
            "tag": validated.tag,
            "shortfall": shortfall,
        },
    }


def get_client_ip(
    headers: Mapping[str, str] | None, fallback: str = "unknown"
) -> str:
    """Ambil IP klien dari header proxy (Vercel) atau koneksi langsung."""
    if headers:
        lowered = {str(key).lower(): value for key, value in headers.items()}
        forwarded = lowered.get("x-forwarded-for", "")
        if forwarded:
            first = forwarded.split(",", 1)[0].strip()
            if first:
                return first
        real_ip = lowered.get("x-real-ip", "").strip()
        if real_ip:
            return real_ip
    return fallback or "unknown"


def _json_bytes(data: dict[str, Any]) -> bytes:
    return json.dumps(data, ensure_ascii=False).encode("utf-8")


def handle_http_request(
    method: str,
    path: str,
    headers: Mapping[str, str] | None,
    body: bytes,
    *,
    client: Any | None = None,
    limiter: RateLimiter | None = None,
    sleep: Callable[[float], Any] = time.sleep,
    client_ip: str | None = None,
) -> tuple[int, dict[str, str], bytes]:
    """Adapter HTTP murni untuk dipakai serverless Vercel dan server lokal."""
    clean_path = (path or "/").split("?", 1)[0].rstrip("/") or "/"
    if clean_path != "/api/generate":
        status, data = _error_json(404, "not_found", "Endpoint tidak ditemukan.")
        return status, dict(_JSON_HEADERS), _json_bytes(data)

    if method.upper() != "POST":
        status, data = _error_json(
            405, "method_not_allowed", "Gunakan metode POST."
        )
        response_headers = dict(_JSON_HEADERS)
        response_headers["Allow"] = "POST"
        return status, response_headers, _json_bytes(data)

    if len(body) > MAX_BODY_BYTES:
        status, data = _error_json(
            413, "payload_too_large", "Permintaan terlalu besar."
        )
        return status, dict(_JSON_HEADERS), _json_bytes(data)

    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        status, data = _error_json(
            400, "invalid_json", "Body permintaan bukan JSON yang valid."
        )
        return status, dict(_JSON_HEADERS), _json_bytes(data)

    ip = client_ip or get_client_ip(headers)
    status, data = handle_generate_request(
        payload,
        client_ip=ip,
        client=client,
        limiter=limiter,
        sleep=sleep,
    )
    return status, dict(_JSON_HEADERS), _json_bytes(data)


def api_configured() -> bool:
    return bool(os.environ.get("GEMINI_API_KEY", "").strip())
