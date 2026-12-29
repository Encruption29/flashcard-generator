from __future__ import annotations

import io
from pathlib import Path

import pytest

from flashcard import loaders
from flashcard.loaders import (
    ImageInput,
    InputError,
    load_path,
    load_stdin,
    load_text,
)


def test_load_text_normalizes_and_strips() -> None:
    loaded = load_text("  baris satu\r\nbaris dua\r  ")
    assert loaded.text == "baris satu\nbaris dua"
    assert loaded.warnings == []
    assert loaded.images == []
    assert loaded.source == "teks"


def test_load_text_truncates_with_warning() -> None:
    loaded = load_text("abcdefghij", max_chars=4)
    assert loaded.text == "abcd"
    assert loaded.warnings and "dipotong ke 4 karakter" in loaded.warnings[0]
    assert "sebelumnya 10 karakter" in loaded.warnings[0]


@pytest.mark.parametrize("text", ["", "   \n\t  "])
def test_load_text_empty(text: str) -> None:
    with pytest.raises(InputError, match="kosong"):
        load_text(text)


def test_load_text_invalid_max_chars() -> None:
    with pytest.raises(ValueError):
        load_text("isi", max_chars=0)


def test_load_stdin() -> None:
    loaded = load_stdin(io.StringIO("catatan dari pipa"))
    assert loaded.text == "catatan dari pipa"
    assert loaded.source == "stdin"


@pytest.mark.parametrize("name", ["notes.md", "notes.txt", "notes.markdown"])
def test_load_path_text_files(tmp_path: Path, name: str) -> None:
    path = tmp_path / name
    path.write_text("  Isi catatan\r\n", encoding="utf-8")
    loaded = load_path(str(path))
    assert loaded.text == "Isi catatan"
    assert loaded.source == str(path)
    assert loaded.images == []


def test_load_path_missing(tmp_path: Path) -> None:
    with pytest.raises(InputError, match="tidak ditemukan"):
        load_path(str(tmp_path / "hilang.md"))


def test_load_path_directory(tmp_path: Path) -> None:
    with pytest.raises(InputError, match="folder"):
        load_path(str(tmp_path))


def test_load_path_unsupported_suffix(tmp_path: Path) -> None:
    path = tmp_path / "data.docx"
    path.write_text("x", encoding="utf-8")
    with pytest.raises(InputError, match="tidak didukung"):
        load_path(str(path))


def test_load_path_text_too_large(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "besar.txt"
    path.write_text("0123456789", encoding="utf-8")
    monkeypatch.setattr(loaders, "MAX_TEXT_FILE_BYTES", 4)
    with pytest.raises(InputError, match="terlalu besar"):
        load_path(str(path))


def test_load_path_text_empty_file(tmp_path: Path) -> None:
    path = tmp_path / "kosong.md"
    path.write_text("   \n", encoding="utf-8")
    with pytest.raises(InputError, match="kosong"):
        load_path(str(path))


@pytest.mark.parametrize(
    ("name", "mime"),
    [
        ("foto.png", "image/png"),
        ("foto.jpg", "image/jpeg"),
        ("foto.jpeg", "image/jpeg"),
        ("foto.webp", "image/webp"),
    ],
)
def test_load_path_image(tmp_path: Path, name: str, mime: str) -> None:
    path = tmp_path / name
    path.write_bytes(b"\x89PNG-data-contoh")
    loaded = load_path(str(path))
    assert loaded.text is None
    assert loaded.source == str(path)
    assert loaded.images == [
        ImageInput(data=b"\x89PNG-data-contoh", mime_type=mime, name=name)
    ]


def test_load_path_image_empty(tmp_path: Path) -> None:
    path = tmp_path / "kosong.png"
    path.write_bytes(b"")
    with pytest.raises(InputError, match="kosong"):
        load_path(str(path))


def test_load_path_image_too_large(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "besar.png"
    path.write_bytes(b"1234567890")
    monkeypatch.setattr(loaders, "MAX_IMAGE_BYTES", 4)
    with pytest.raises(InputError, match="terlalu besar"):
        load_path(str(path))


class FakePage:
    def __init__(self, text: str | None) -> None:
        self._text = text

    def extract_text(self) -> str | None:
        return self._text


class FakeReader:
    def __init__(self, pages: list[FakePage], *, encrypted: bool = False, decrypt_ok: int = 1) -> None:
        self.pages = pages
        self.is_encrypted = encrypted
        self.decrypt_ok = decrypt_ok
        self.passwords: list[str] = []

    def decrypt(self, password: str) -> int:
        self.passwords.append(password)
        return self.decrypt_ok


def test_load_path_pdf_extracts_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "materi.pdf"
    path.write_bytes(b"%PDF-palsu")
    reader = FakeReader([FakePage("Halaman satu"), FakePage(None), FakePage("Halaman dua")])
    monkeypatch.setattr(loaders, "PdfReader", lambda _stream: reader)
    loaded = load_path(str(path))
    assert loaded.text == "Halaman satu\n\nHalaman dua"
    assert loaded.source == str(path)


def test_load_path_pdf_empty_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "scan.pdf"
    path.write_bytes(b"%PDF-palsu")
    monkeypatch.setattr(loaders, "PdfReader", lambda _stream: FakeReader([FakePage("  ")]))
    with pytest.raises(InputError, match="tidak berisi teks"):
        load_path(str(path))


def test_load_path_pdf_encrypted_without_password(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "kunci.pdf"
    path.write_bytes(b"%PDF-palsu")
    reader = FakeReader([FakePage("rahasia")], encrypted=True, decrypt_ok=0)
    monkeypatch.setattr(loaders, "PdfReader", lambda _stream: reader)
    with pytest.raises(InputError, match="terenkripsi"):
        load_path(str(path))
    assert reader.passwords == [""]


def test_load_path_pdf_encrypted_with_empty_password(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "kunci.pdf"
    path.write_bytes(b"%PDF-palsu")
    reader = FakeReader([FakePage("boleh dibaca")], encrypted=True, decrypt_ok=1)
    monkeypatch.setattr(loaders, "PdfReader", lambda _stream: reader)
    loaded = load_path(str(path))
    assert loaded.text == "boleh dibaca"


def test_load_path_pdf_invalid_file(tmp_path: Path) -> None:
    path = tmp_path / "rusak.pdf"
    path.write_bytes(b"bukan pdf sama sekali")
    with pytest.raises(InputError, match="Gagal membaca PDF"):
        load_path(str(path))


def test_load_path_pdf_too_large(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "besar.pdf"
    path.write_bytes(b"%PDF-0123456789")
    monkeypatch.setattr(loaders, "MAX_PDF_BYTES", 4)
    with pytest.raises(InputError, match="terlalu besar"):
        load_path(str(path))
