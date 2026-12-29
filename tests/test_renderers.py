from __future__ import annotations

import csv
import io
import json

import pytest

from flashcard.renderers import RenderError, render_deck
from flashcard.schema import Deck, Flashcard, QuizQuestion


@pytest.fixture
def deck() -> Deck:
    return Deck(
        flashcards=[
            Flashcard(front="Apa fungsi mitokondria?", back="Menghasilkan ATP.", tag="biologi"),
            Flashcard(front="Apa itu fotosintesis?", back="Proses membuat makanan.", tag="biologi sel"),
        ],
        quiz=[
            QuizQuestion(
                question="Organel mana yang menghasilkan ATP?",
                options=["Ribosom", "Mitokondria", "Lisosom", "Vakuola"],
                answer="Mitokondria",
                explanation="Mitokondria tempat respirasi sel.",
            )
        ],
    )


def test_markdown_flashcards(deck: Deck) -> None:
    out = render_deck(deck, mode="flashcard", fmt="md")
    assert out.startswith("# Flashcards\n\n## 1. Apa fungsi mitokondria?")
    assert "**Jawaban:** Menghasilkan ATP." in out
    assert "**Tag:** biologi" in out
    assert "## 2. Apa itu fotosintesis?" in out
    assert "Kuis" not in out
    assert not out.endswith("\n")


def test_markdown_quiz_and_answer_letter(deck: Deck) -> None:
    out = render_deck(deck, mode="quiz", fmt="md", lang="id")
    assert out.startswith("# Kuis\n")
    assert "- A. Ribosom" in out
    assert "- D. Vakuola" in out
    assert "**Jawaban:** B. Mitokondria" in out
    assert "**Penjelasan:** Mitokondria tempat respirasi sel." in out
    assert "Flashcards" not in out


def test_markdown_quiz_english_labels(deck: Deck) -> None:
    out = render_deck(deck, mode="quiz", fmt="md", lang="en")
    assert out.startswith("# Quiz\n")
    assert "**Answer:** B. Mitokondria" in out
    assert "**Explanation:**" in out


def test_markdown_both(deck: Deck) -> None:
    out = render_deck(deck, mode="both", fmt="md")
    assert "# Flashcards" in out
    assert "# Kuis" in out
    assert out.index("# Flashcards") < out.index("# Kuis")


def test_markdown_collapses_whitespace_in_heading() -> None:
    deck = Deck(
        flashcards=[Flashcard(front="Apa  itu\nmitokondria?", back="ATP", tag="t")],
    )
    out = render_deck(deck, mode="flashcard", fmt="md")
    assert "## 1. Apa itu mitokondria?" in out


def test_json_flashcard(deck: Deck) -> None:
    data = json.loads(render_deck(deck, mode="flashcard", fmt="json"))
    assert isinstance(data, list)
    assert data[0] == {
        "front": "Apa fungsi mitokondria?",
        "back": "Menghasilkan ATP.",
        "tag": "biologi",
    }


def test_json_quiz(deck: Deck) -> None:
    data = json.loads(render_deck(deck, mode="quiz", fmt="json"))
    assert data[0]["answer"] == "Mitokondria"
    assert data[0]["options"] == ["Ribosom", "Mitokondria", "Lisosom", "Vakuola"]


def test_json_both(deck: Deck) -> None:
    data = json.loads(render_deck(deck, mode="both", fmt="json"))
    assert set(data) == {"flashcards", "quiz"}
    assert len(data["flashcards"]) == 2
    assert len(data["quiz"]) == 1


def test_csv_flashcard(deck: Deck) -> None:
    out = render_deck(deck, mode="flashcard", fmt="csv")
    rows = list(csv.reader(io.StringIO(out)))
    assert rows[0] == ["front", "back", "tag"]
    assert rows[1] == ["Apa fungsi mitokondria?", "Menghasilkan ATP.", "biologi"]
    assert len(rows) == 3


def test_csv_quiz(deck: Deck) -> None:
    out = render_deck(deck, mode="quiz", fmt="csv")
    rows = list(csv.reader(io.StringIO(out)))
    assert rows[0] == [
        "question",
        "option_a",
        "option_b",
        "option_c",
        "option_d",
        "answer",
        "explanation",
    ]
    assert rows[1][1:5] == ["Ribosom", "Mitokondria", "Lisosom", "Vakuola"]
    assert rows[1][5] == "Mitokondria"


def test_tsv_flashcard_is_anki_ready() -> None:
    deck = Deck(
        flashcards=[
            Flashcard(
                front="Baris satu\nbaris dua",
                back="Ada\ttab dan\nnewline",
                tag="biologi sel",
            ),
            Flashcard(front="Q", back="A", tag="  "),
        ]
    )
    out = render_deck(deck, mode="flashcard", fmt="tsv")
    lines = out.split("\n")
    assert lines[0] == "Baris satu<br>baris dua\tAda tab dan<br>newline\tbiologi_sel"
    assert lines[1] == "Q\tA\tumum"
    assert len(lines) == 2
    assert all(len(line.split("\t")) == 3 for line in lines)


def test_tsv_quiz_has_header(deck: Deck) -> None:
    out = render_deck(deck, mode="quiz", fmt="tsv")
    rows = [line.split("\t") for line in out.split("\n")]
    assert rows[0][0] == "question"
    assert len(rows[0]) == 7
    assert rows[1][1:5] == ["Ribosom", "Mitokondria", "Lisosom", "Vakuola"]


@pytest.mark.parametrize("fmt", ["csv", "tsv"])
def test_both_mode_rejects_csv_tsv(deck: Deck, fmt: str) -> None:
    with pytest.raises(RenderError):
        render_deck(deck, mode="both", fmt=fmt)


def test_empty_deck_rejected() -> None:
    empty = Deck()
    with pytest.raises(RenderError):
        render_deck(empty, mode="flashcard", fmt="md")
    with pytest.raises(RenderError):
        render_deck(empty, mode="quiz", fmt="md")
    with pytest.raises(RenderError):
        render_deck(Deck(flashcards=[Flashcard(front="F", back="B", tag="t")]), mode="both", fmt="md")
    with pytest.raises(RenderError):
        render_deck(Deck(quiz=[QuizQuestion(
            question="Q", options=["A", "B", "C", "D"], answer="A", explanation="E"
        )]), mode="both", fmt="md")


def test_invalid_arguments(deck: Deck) -> None:
    with pytest.raises(ValueError):
        render_deck(deck, mode="lain", fmt="md")
    with pytest.raises(ValueError):
        render_deck(deck, mode="flashcard", fmt="pdf")
    with pytest.raises(ValueError):
        render_deck(deck, mode="flashcard", fmt="md", lang="fr")
