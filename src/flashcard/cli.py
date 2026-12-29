"""Antarmuka command line `flashcard`."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from dotenv import load_dotenv

from . import __version__
from .gemini import (
    FlashcardError,
    MissingAPIKeyError,
    generate_deck,
)
from .loaders import (
    MAX_TEXT_CHARS,
    InputError,
    load_path,
    load_stdin,
    load_text,
)
from .prompts import DEFAULT_MODEL, QUALITY_MODEL, SUPPORTED_LANGS
from .renderers import FORMATS, RenderError, render_deck
from .schema import MODES

PROJECT_ROOT = Path(__file__).resolve().parents[2]
_TOKEN_RE = re.compile(
    r"(?i)\b(?:AIza[0-9A-Za-z_-]{20,}|sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,})\b"
)

EPILOG = f"""\
contoh:
  flashcard --text "Fotosintesis adalah proses..." --count 15 --format md
  flashcard notes.md --count 20 --format csv -o out/flashcards.csv
  flashcard notes.md --mode quiz --count 10 --format json
  flashcard foto-catatan.jpg --count 10 --format md
  cat notes.md | flashcard --count 10 --format json

Mode: flashcard | quiz | both. Format: md | json | csv | tsv.
Model default: {DEFAULT_MODEL} (free tier). Model kualitas: {QUALITY_MODEL}.
API key dibaca dari GEMINI_API_KEY (environment atau .env lokal).
"""


def _positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("harus berupa bilangan bulat") from exc
    if number <= 0:
        raise argparse.ArgumentTypeError("harus lebih dari 0")
    return number


def _count_type(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("harus berupa bilangan bulat") from exc
    if not 1 <= number <= 50:
        raise argparse.ArgumentTypeError("harus antara 1 dan 50")
    return number


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="flashcard",
        description=(
            "Ubah catatan, PDF teks, atau foto catatan menjadi flashcard dan "
            "kuis pilihan ganda memakai Gemini API."
        ),
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    parser.add_argument(
        "file",
        nargs="?",
        metavar="FILE",
        help=(
            "file catatan (.txt/.md/.pdf) atau gambar (.png/.jpg/.jpeg/.webp); "
            "'-' = stdin"
        ),
    )
    parser.add_argument(
        "--text", metavar="TEXT", help="catatan langsung sebagai teks"
    )
    parser.add_argument(
        "--count",
        type=_count_type,
        default=10,
        metavar="N",
        help="jumlah flashcard/soal per jenis, 1-50 (default: 10)",
    )
    parser.add_argument(
        "--mode",
        choices=MODES,
        default="flashcard",
        help="jenis keluaran (default: flashcard)",
    )
    parser.add_argument(
        "--format",
        choices=FORMATS,
        default=None,
        help="format keluaran: md|json|csv|tsv (default: md)",
    )
    parser.add_argument(
        "--json", action="store_true", help="alias untuk --format json"
    )
    parser.add_argument(
        "--lang",
        choices=SUPPORTED_LANGS,
        default="id",
        help="bahasa flashcard/kuis (default: id)",
    )
    parser.add_argument(
        "--tag",
        metavar="TAG",
        help="tag default untuk semua flashcard (maks 50 karakter)",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=f"model Gemini (default: {DEFAULT_MODEL})",
    )
    parser.add_argument(
        "--max-chars",
        type=_positive_int,
        default=MAX_TEXT_CHARS,
        metavar="N",
        help=f"batas karakter catatan yang dikirim (default: {MAX_TEXT_CHARS})",
    )
    parser.add_argument(
        "-o",
        "--output",
        metavar="FILE",
        help="simpan output ke file ('-' = stdout); folder dibuat otomatis",
    )
    parser.add_argument(
        "-q", "--quiet", action="store_true", help="sembunyikan pesan informasi"
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="tampilkan info tambahan (tanpa membocorkan API key)",
    )
    return parser


def _load_env() -> None:
    cwd = Path.cwd()
    load_dotenv(cwd / ".env", override=False)
    if PROJECT_ROOT != cwd:
        load_dotenv(PROJECT_ROOT / ".env", override=False)


def _info(args: argparse.Namespace, message: str) -> None:
    if not args.quiet:
        print(message, file=sys.stderr)


def _fail(message: str) -> None:
    print(f"[x] {message}", file=sys.stderr)


def _safe_internal_detail(exc: BaseException) -> str:
    detail = _TOKEN_RE.sub("[REDACTED]", str(exc))
    detail = " ".join(detail.split())
    return f"{type(exc).__name__}: {detail[:300]}"


def _resolve_format(
    parser: argparse.ArgumentParser, args: argparse.Namespace
) -> str:
    if args.json:
        if args.format is not None and args.format != "json":
            parser.error("--json tidak bisa digabung dengan --format selain json.")
        fmt = "json"
    else:
        fmt = args.format or "md"
    if args.mode == "both" and fmt in ("csv", "tsv"):
        parser.error("--mode both hanya mendukung --format md atau json.")
    return fmt


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    fmt = _resolve_format(parser, args)

    if args.file is not None and args.text is not None:
        parser.error("FILE dan --text tidak bisa digabung.")
    tag: str | None = None
    if args.tag is not None:
        tag = args.tag.strip()
        if not tag:
            parser.error("--tag tidak boleh kosong.")
        if len(tag) > 50:
            parser.error("--tag maksimal 50 karakter.")

    try:
        if args.text is not None:
            loaded = load_text(args.text, max_chars=args.max_chars)
        elif args.file is not None:
            if args.file == "-":
                loaded = load_stdin(sys.stdin, max_chars=args.max_chars)
            else:
                loaded = load_path(args.file, max_chars=args.max_chars)
        else:
            if sys.stdin.isatty():
                raise InputError(
                    "Tidak ada input catatan. Berikan FILE, --text, atau pipa "
                    "stdin. Lihat --help untuk contoh."
                )
            loaded = load_stdin(sys.stdin, max_chars=args.max_chars)
    except InputError as exc:
        _fail(str(exc))
        return 2
    except KeyboardInterrupt:
        _fail("Dibatalkan.")
        return 130

    for warning in loaded.warnings:
        _info(args, f"[!] {warning}")
    if args.verbose:
        _info(
            args,
            f"[i] mode={args.mode} count={args.count} format={fmt} "
            f"model={args.model} sumber={loaded.source} "
            f"teks={len(loaded.text or '')} char gambar={len(loaded.images)}",
        )
    _info(
        args,
        "[i] Free tier Gemini: data yang dikirim dapat dipakai Google dan "
        "dibaca reviewer. Jangan kirim catatan berisi data pribadi/rahasia.",
    )

    _load_env()
    try:
        deck = generate_deck(
            mode=args.mode,
            count=args.count,
            notes=loaded.text,
            images=loaded.images,
            lang=args.lang,
            tag=tag,
            model=args.model,
        )
    except MissingAPIKeyError as exc:
        _fail(str(exc))
        return 2
    except FlashcardError as exc:
        _fail(str(exc))
        return 1
    except KeyboardInterrupt:
        _fail("Dibatalkan.")
        return 130
    except Exception as exc:  # noqa: BLE001
        if args.verbose:
            _fail(f"Kesalahan internal: {_safe_internal_detail(exc)}")
        else:
            _fail("Terjadi kesalahan tak terduga. Jalankan dengan --verbose untuk detail.")
        return 1

    if args.mode in ("flashcard", "both") and len(deck.flashcards) < args.count:
        _info(
            args,
            f"[!] Diminta {args.count} flashcard, Gemini mengembalikan "
            f"{len(deck.flashcards)}.",
        )
    if args.mode in ("quiz", "both") and len(deck.quiz) < args.count:
        _info(
            args,
            f"[!] Diminta {args.count} soal kuis, Gemini mengembalikan "
            f"{len(deck.quiz)}.",
        )

    try:
        output = render_deck(deck, mode=args.mode, fmt=fmt, lang=args.lang)
    except (RenderError, ValueError) as exc:
        _fail(str(exc))
        return 2

    if args.output and args.output != "-":
        path = Path(args.output).expanduser()
        try:
            if path.exists() and path.is_dir():
                raise IsADirectoryError("path adalah folder")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(output + "\n", encoding="utf-8")
        except OSError as exc:
            _fail(f"Gagal menulis file {args.output}: {exc.strerror or exc}")
            return 1
        counts: list[str] = []
        if args.mode in ("flashcard", "both"):
            counts.append(f"{len(deck.flashcards)} flashcard")
        if args.mode in ("quiz", "both"):
            counts.append(f"{len(deck.quiz)} soal kuis")
        _info(
            args,
            f"[i] Tersimpan ke {args.output} ({', '.join(counts)}).",
        )
        return 0

    try:
        print(output)
    except BrokenPipeError:
        return 0
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
