"""Muat catatan dari teks, stdin, file .txt/.md, PDF teks, atau gambar."""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from pathlib import Path
from typing import TextIO

from pypdf import PdfReader

MAX_TEXT_CHARS = 20000
MAX_TEXT_FILE_BYTES = 20 * 1024 * 1024
MAX_PDF_BYTES = 20 * 1024 * 1024
MAX_IMAGE_BYTES = 10 * 1024 * 1024

TEXT_SUFFIXES = {".txt", ".md", ".markdown"}
IMAGE_MIME_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}


class InputError(Exception):
    """Input catatan tidak valid; pesan aman ditampilkan ke pengguna."""


@dataclass(frozen=True)
class ImageInput:
    data: bytes
    mime_type: str
    name: str


@dataclass
class LoadedInput:
    text: str | None = None
    images: list[ImageInput] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    source: str = "teks"


def _normalize_and_truncate(
    text: str, max_chars: int, *, label: str
) -> tuple[str, list[str]]:
    if max_chars <= 0:
        raise ValueError("max_chars harus lebih dari 0")
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        raise InputError(f"Catatan kosong ({label}). Berikan materi belajar yang berisi teks.")
    warnings: list[str] = []
    if len(normalized) > max_chars:
        warnings.append(
            f"Catatan dipotong ke {max_chars} karakter "
            f"(sebelumnya {len(normalized)} karakter)."
        )
        normalized = normalized[:max_chars]
    return normalized, warnings


def load_text(
    text: str, *, max_chars: int = MAX_TEXT_CHARS, label: str = "teks"
) -> LoadedInput:
    """Muat catatan dari string. Gagal ramah jika kosong."""
    processed, warnings = _normalize_and_truncate(text, max_chars, label=label)
    return LoadedInput(text=processed, warnings=warnings, source=label)


def load_stdin(
    stream: TextIO, *, max_chars: int = MAX_TEXT_CHARS
) -> LoadedInput:
    return load_text(stream.read(), max_chars=max_chars, label="stdin")


def _extract_pdf_text(path: Path) -> str:
    try:
        reader = PdfReader(io.BytesIO(path.read_bytes()))
        if getattr(reader, "is_encrypted", False):
            try:
                decrypted = reader.decrypt("")
            except Exception:  # noqa: BLE001
                decrypted = 0
            if not decrypted:
                raise InputError(
                    f"PDF terenkripsi dan tidak bisa dibuka: {path}. "
                    "Hapus password PDF dulu."
                )
        pages = [(page.extract_text() or "").strip() for page in reader.pages]
    except InputError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise InputError(f"Gagal membaca PDF {path.name}: {exc}") from exc
    return "\n\n".join(page for page in pages if page)


def load_path(path_str: str, *, max_chars: int = MAX_TEXT_CHARS) -> LoadedInput:
    """Muat catatan dari file teks, PDF, atau gambar (foto catatan)."""
    path = Path(path_str).expanduser()
    if not path.exists():
        raise InputError(f"File tidak ditemukan: {path_str}")
    if path.is_dir():
        raise InputError(f"Path adalah folder, bukan file: {path_str}")
    if not path.is_file():
        raise InputError(f"Bukan file biasa: {path_str}")

    suffix = path.suffix.lower()
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise InputError(f"Gagal membaca file {path_str}: {exc.strerror or exc}") from exc

    if suffix in TEXT_SUFFIXES:
        if size > MAX_TEXT_FILE_BYTES:
            raise InputError("File catatan terlalu besar (maksimal 20 MB).")
        try:
            raw = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise InputError(
                f"Gagal membaca file {path_str}: {exc.strerror or exc}"
            ) from exc
        loaded = load_text(raw, max_chars=max_chars, label=f"file {path.name}")
        loaded.source = str(path)
        return loaded

    if suffix == ".pdf":
        if size > MAX_PDF_BYTES:
            raise InputError("File PDF terlalu besar (maksimal 20 MB).")
        extracted = _extract_pdf_text(path)
        if not extracted.strip():
            raise InputError(
                f"PDF tidak berisi teks yang bisa diekstrak: {path_str}. "
                "Jika ini PDF hasil scan, gunakan foto halaman sebagai gambar."
            )
        loaded = load_text(extracted, max_chars=max_chars, label=f"PDF {path.name}")
        loaded.source = str(path)
        return loaded

    if suffix in IMAGE_MIME_TYPES:
        if size <= 0:
            raise InputError(f"File gambar kosong: {path_str}")
        if size > MAX_IMAGE_BYTES:
            raise InputError("File gambar terlalu besar (maksimal 10 MB).")
        try:
            data = path.read_bytes()
        except OSError as exc:
            raise InputError(
                f"Gagal membaca gambar {path_str}: {exc.strerror or exc}"
            ) from exc
        image = ImageInput(
            data=data, mime_type=IMAGE_MIME_TYPES[suffix], name=path.name
        )
        return LoadedInput(images=[image], source=str(path))

    supported = ", ".join(sorted(TEXT_SUFFIXES | {".pdf"} | set(IMAGE_MIME_TYPES)))
    raise InputError(f"Format file tidak didukung: {suffix or '(tanpa ekstensi)'}. Didukung: {supported}")
