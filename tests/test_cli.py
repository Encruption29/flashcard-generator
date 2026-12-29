from __future__ import annotations

import io
import json
import os
import sys
from pathlib import Path
from typing import Any

import pytest

from flashcard import cli
from flashcard.gemini import FlashcardError, MissingAPIKeyError
from flashcard.prompts import DEFAULT_MODEL
from flashcard.renderers import RenderError
from flashcard.schema import Deck, Flashcard, QuizQuestion

_ORIGINAL_LOAD_ENV = cli._load_env


class FakeStdin(io.StringIO):
    def __init__(self, text: str = "", tty: bool = False) -> None:
        super().__init__(text)
        self._tty = tty

    def isatty(self) -> bool:
        return self._tty


def sample_deck(n_cards: int = 2, n_quiz: int = 1) -> Deck:
    cards = [
        Flashcard(
            front=f"Pertanyaan contoh {i}?",
            back=f"Jawaban contoh {i}.",
            tag="biologi",
        )
        for i in range(1, n_cards + 1)
    ]
    quiz = [
        QuizQuestion(
            question=f"Soal contoh {i}?",
            options=["Ribosom", "Mitokondria", "Lisosom", "Vakuola"],
            answer="Mitokondria",
            explanation="Mitokondria tempat respirasi sel.",
        )
        for i in range(1, n_quiz + 1)
    ]
    return Deck(flashcards=cards, quiz=quiz)


@pytest.fixture(autouse=True)
def _no_env_file(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "_load_env", lambda: None)


def run_cli(
    monkeypatch: pytest.MonkeyPatch,
    argv: list[str],
    stdin_text: str = "",
    *,
    tty: bool = False,
) -> int:
    monkeypatch.setattr(sys, "stdin", FakeStdin(stdin_text, tty=tty))
    return cli.main(argv)


def install_fake_generate(
    monkeypatch: pytest.MonkeyPatch,
    deck: Deck | None = None,
    error: BaseException | None = None,
) -> dict[str, Any]:
    captured: dict[str, Any] = {}

    def fake(**kwargs: Any) -> Deck:
        captured.update(kwargs)
        if error is not None:
            raise error
        return deck if deck is not None else sample_deck()

    monkeypatch.setattr(cli, "generate_deck", fake)
    return captured


def test_help_and_version_work_without_key(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    for option in ("--count", "--mode", "--format", "--tag", "--lang", "--output", "--text"):
        assert option in out

    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    assert "flashcard 0.1.0" in capsys.readouterr().out


def test_missing_input_in_tty(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    code = run_cli(monkeypatch, [], tty=True)
    assert code == 2
    assert "Tidak ada input catatan" in capsys.readouterr().err


def test_empty_stdin_pipe(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    code = run_cli(monkeypatch, [], stdin_text="   ", tty=False)
    assert code == 2
    assert "kosong" in capsys.readouterr().err


def test_text_input_success(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    captured = install_fake_generate(monkeypatch)
    code = run_cli(
        monkeypatch,
        ["--text", "Fotosintesis adalah proses tumbuhan.", "--count", "2", "--tag", " biologi "],
    )
    assert code == 0
    result = capsys.readouterr()
    assert result.out.startswith("# Flashcards")
    assert "Pertanyaan contoh 1?" in result.out
    assert "Free tier Gemini" in result.err
    assert captured["notes"] == "Fotosintesis adalah proses tumbuhan."
    assert captured["mode"] == "flashcard"
    assert captured["count"] == 2
    assert captured["lang"] == "id"
    assert captured["model"] == DEFAULT_MODEL
    assert captured["tag"] == "biologi"
    assert captured["images"] == []


def test_quiet_hides_notices(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    install_fake_generate(monkeypatch)
    code = run_cli(monkeypatch, ["--text", "catatan", "--count", "2", "-q"])
    assert code == 0
    result = capsys.readouterr()
    assert result.out
    assert result.err == ""


def test_verbose_shows_info(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    captured = install_fake_generate(monkeypatch)
    code = run_cli(
        monkeypatch,
        ["--text", "catatan", "--count", "2", "-v", "--model", "gemini-contoh"],
    )
    assert code == 0
    err = capsys.readouterr().err
    assert "mode=flashcard count=2 format=md" in err
    assert "model=gemini-contoh" in err
    assert "sumber=teks" in err
    assert captured["model"] == "gemini-contoh"


def test_file_input(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    notes = tmp_path / "notes.md"
    notes.write_text("  Isi catatan dari file.\n", encoding="utf-8")
    captured = install_fake_generate(monkeypatch)
    code = run_cli(monkeypatch, [str(notes), "--count", "2", "-v"])
    assert code == 0
    assert captured["notes"] == "Isi catatan dari file."
    assert str(notes) in capsys.readouterr().err


def test_stdin_default_pipe(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    captured = install_fake_generate(monkeypatch)
    code = run_cli(monkeypatch, ["--count", "2"], stdin_text="catatan dari pipa", tty=False)
    assert code == 0
    assert captured["notes"] == "catatan dari pipa"
    assert "# Flashcards" in capsys.readouterr().out


def test_stdin_dash_argument(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    captured = install_fake_generate(monkeypatch)
    code = run_cli(monkeypatch, ["-", "--count", "2"], stdin_text="catatan dash", tty=False)
    assert code == 0
    assert captured["notes"] == "catatan dash"


def test_file_and_text_conflict(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    notes = tmp_path / "notes.md"
    notes.write_text("x", encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        run_cli(monkeypatch, [str(notes), "--text", "x"])
    assert exc.value.code == 2
    assert "tidak bisa digabung" in capsys.readouterr().err


def test_json_conflicts_with_other_format(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exc:
        run_cli(monkeypatch, ["--text", "x", "--json", "--format", "csv"])
    assert exc.value.code == 2
    assert "--json" in capsys.readouterr().err


@pytest.mark.parametrize("fmt", ["csv", "tsv"])
def test_both_mode_rejects_csv_tsv(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], fmt: str
) -> None:
    with pytest.raises(SystemExit) as exc:
        run_cli(monkeypatch, ["--text", "x", "--mode", "both", "--format", fmt])
    assert exc.value.code == 2
    assert "--mode both" in capsys.readouterr().err


@pytest.mark.parametrize("value", ["0", "51", "-1", "abc"])
def test_count_validation(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], value: str
) -> None:
    with pytest.raises(SystemExit) as exc:
        run_cli(monkeypatch, ["--text", "x", "--count", value])
    assert exc.value.code == 2
    assert "--count" in capsys.readouterr().err


@pytest.mark.parametrize("value", ["   ", "x" * 51])
def test_tag_validation(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], value: str
) -> None:
    with pytest.raises(SystemExit) as exc:
        run_cli(monkeypatch, ["--text", "x", "--tag", value])
    assert exc.value.code == 2
    assert "--tag" in capsys.readouterr().err


def test_max_chars_warning_and_truncation(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    captured = install_fake_generate(monkeypatch)
    code = run_cli(
        monkeypatch,
        ["--text", "abcdefghij", "--max-chars", "4", "--count", "2"],
    )
    assert code == 0
    assert captured["notes"] == "abcd"
    assert "dipotong ke 4 karakter" in capsys.readouterr().err


def test_missing_api_key_is_reported(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    install_fake_generate(monkeypatch, error=MissingAPIKeyError("GEMINI_API_KEY belum diisi."))
    code = run_cli(monkeypatch, ["--text", "x"])
    assert code == 2
    assert "[x] GEMINI_API_KEY belum diisi." in capsys.readouterr().err


def test_flashcard_error_returns_1(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    install_fake_generate(monkeypatch, error=FlashcardError("Kuota harian habis."))
    code = run_cli(monkeypatch, ["--text", "x"])
    assert code == 1
    assert "[x] Kuota harian habis." in capsys.readouterr().err


def test_keyboard_interrupt_returns_130(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    install_fake_generate(monkeypatch, error=KeyboardInterrupt())
    code = run_cli(monkeypatch, ["--text", "x"])
    assert code == 130
    assert "Dibatalkan" in capsys.readouterr().err


def test_unexpected_error_hidden_without_verbose(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    install_fake_generate(monkeypatch, error=RuntimeError("rahasia internal"))
    code = run_cli(monkeypatch, ["--text", "x"])
    assert code == 1
    err = capsys.readouterr().err
    assert "Terjadi kesalahan tak terduga" in err
    assert "rahasia internal" not in err
    assert "Traceback" not in err


def test_unexpected_error_shown_with_verbose_and_redacted(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    token = "AIza" + "C" * 30
    install_fake_generate(monkeypatch, error=RuntimeError(f"bocor {token}"))
    code = run_cli(monkeypatch, ["--text", "x", "-v"])
    assert code == 1
    err = capsys.readouterr().err
    assert "RuntimeError" in err
    assert token not in err
    assert "[REDACTED]" in err


def test_output_file_creation(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    install_fake_generate(monkeypatch, deck=sample_deck(n_cards=2, n_quiz=1))
    out_path = tmp_path / "keluaran" / "flashcards.md"
    code = run_cli(
        monkeypatch,
        ["--text", "catatan", "--count", "2", "-o", str(out_path)],
    )
    assert code == 0
    result = capsys.readouterr()
    assert result.out == ""
    assert "Tersimpan ke" in result.err
    assert "2 flashcard" in result.err
    content = out_path.read_text(encoding="utf-8")
    assert content.startswith("# Flashcards")
    assert content.endswith("\n")


def test_output_file_both_mode_counts(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    install_fake_generate(monkeypatch, deck=sample_deck(n_cards=1, n_quiz=1))
    out_path = tmp_path / "both.json"
    code = run_cli(
        monkeypatch,
        [
            "--text",
            "catatan",
            "--mode",
            "both",
            "--json",
            "--count",
            "1",
            "-o",
            str(out_path),
        ],
    )
    assert code == 0
    assert "1 flashcard, 1 soal kuis" in capsys.readouterr().err
    data = json.loads(out_path.read_text(encoding="utf-8"))
    assert set(data) == {"flashcards", "quiz"}


def test_output_dash_prints_stdout(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    install_fake_generate(monkeypatch, deck=sample_deck(n_cards=1, n_quiz=1))
    code = run_cli(
        monkeypatch,
        ["--text", "catatan", "--mode", "quiz", "--format", "json", "--count", "1", "-o", "-"],
    )
    assert code == 0
    data = json.loads(capsys.readouterr().out)
    assert data[0]["answer"] == "Mitokondria"


def test_output_write_error(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    install_fake_generate(monkeypatch, deck=sample_deck(n_cards=1, n_quiz=1))
    code = run_cli(
        monkeypatch,
        ["--text", "catatan", "--count", "1", "-o", str(tmp_path)],
    )
    assert code == 1
    assert "Gagal menulis file" in capsys.readouterr().err


def test_short_flashcard_count_warns(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    install_fake_generate(monkeypatch, deck=sample_deck(n_cards=1, n_quiz=1))
    code = run_cli(monkeypatch, ["--text", "catatan", "--count", "5"])
    assert code == 0
    assert "Diminta 5 flashcard" in capsys.readouterr().err


def test_short_quiz_and_both_counts_warn(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    install_fake_generate(monkeypatch, deck=sample_deck(n_cards=1, n_quiz=1))
    code = run_cli(
        monkeypatch, ["--text", "catatan", "--mode", "both", "--count", "3"]
    )
    assert code == 0
    err = capsys.readouterr().err
    assert "Diminta 3 flashcard" in err
    assert "Diminta 3 soal kuis" in err


def test_default_options_and_json_alias(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    captured = install_fake_generate(monkeypatch)
    code = run_cli(monkeypatch, ["--text", "catatan"])
    assert code == 0
    assert captured["mode"] == "flashcard"
    assert captured["count"] == 10
    assert captured["lang"] == "id"
    data = None
    assert "Diminta 10 flashcard" in capsys.readouterr().err

    captured = install_fake_generate(monkeypatch)
    code = run_cli(monkeypatch, ["--text", "catatan", "--json", "--count", "2"])
    assert code == 0
    data = json.loads(capsys.readouterr().out)
    assert isinstance(data, list)
    assert len(data) == 2


def test_english_lang_passed_through(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    captured = install_fake_generate(monkeypatch, deck=sample_deck(n_cards=1, n_quiz=1))
    code = run_cli(
        monkeypatch,
        ["--text", "catatan", "--mode", "quiz", "--lang", "en", "--count", "1"],
    )
    assert code == 0
    assert captured["lang"] == "en"
    out = capsys.readouterr().out
    assert "# Quiz" in out
    assert "**Answer:**" in out


def test_render_error_returns_2(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    captured = install_fake_generate(monkeypatch)

    def broken_render(*args: Any, **kwargs: Any) -> str:
        raise RenderError("tidak bisa dirender")

    monkeypatch.setattr(cli, "render_deck", broken_render)
    code = run_cli(monkeypatch, ["--text", "catatan", "--count", "2"])
    assert code == 2
    assert captured
    assert "tidak bisa dirender" in capsys.readouterr().err


def test_main_calls_load_env_before_generate(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    order: list[str] = []
    monkeypatch.setattr(cli, "_load_env", lambda: order.append("env"))

    def fake_generate(**kwargs: Any) -> Deck:
        order.append("generate")
        return sample_deck()

    monkeypatch.setattr(cli, "generate_deck", fake_generate)
    code = run_cli(monkeypatch, ["--text", "catatan", "--count", "2"])
    assert code == 0
    assert order == ["env", "generate"]


def test_load_env_reads_cwd_and_project_root(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    project = tmp_path / "project"
    cwd = tmp_path / "work"
    project.mkdir()
    cwd.mkdir()
    (project / ".env").write_text("GEMINI_API_KEY=from-project\n", encoding="utf-8")
    (cwd / ".env").write_text("GEMINI_API_KEY=from-cwd\n", encoding="utf-8")
    monkeypatch.setattr(cli, "PROJECT_ROOT", project)
    monkeypatch.chdir(cwd)
    # Ganti objek environ sementara agar load_dotenv tidak meninggalkan
    # variabel palsu di environment test berikutnya.
    monkeypatch.setattr(os, "environ", {})

    _ORIGINAL_LOAD_ENV()
    assert os.environ["GEMINI_API_KEY"] == "from-cwd"

    os.environ.clear()
    os.environ["GEMINI_API_KEY"] = "from-shell"
    _ORIGINAL_LOAD_ENV()
    assert os.environ["GEMINI_API_KEY"] == "from-shell"
