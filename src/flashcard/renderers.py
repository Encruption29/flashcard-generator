"""Renderer output flashcard/kuis: Markdown, JSON, CSV, dan TSV."""

from __future__ import annotations

import csv
import io
import json
import re

from .schema import Deck, Flashcard, QuizQuestion

FORMATS = ("md", "json", "csv", "tsv")

_LABELS = {
    "id": {
        "flashcards": "Flashcards",
        "quiz": "Kuis",
        "answer": "Jawaban",
        "explanation": "Penjelasan",
        "tag": "Tag",
    },
    "en": {
        "flashcards": "Flashcards",
        "quiz": "Quiz",
        "answer": "Answer",
        "explanation": "Explanation",
        "tag": "Tag",
    },
}


class RenderError(ValueError):
    """Format output tidak cocok dengan mode yang dipilih."""


def _label(lang: str, key: str) -> str:
    return _LABELS[lang][key]


def _option_letter(index: int) -> str:
    return chr(ord("A") + index)


def _answer_with_letter(question: QuizQuestion) -> str:
    try:
        index = question.options.index(question.answer)
    except ValueError:
        return question.answer
    return f"{_option_letter(index)}. {question.options[index]}"


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _md_flashcards(cards: list[Flashcard], lang: str) -> str:
    lines = [f"# {_label(lang, 'flashcards')}", ""]
    for index, card in enumerate(cards, start=1):
        lines.append(f"## {index}. {_one_line(card.front)}")
        lines.append("")
        lines.append(f"**{_label(lang, 'answer')}:** {card.back.strip()}")
        lines.append("")
        lines.append(f"**{_label(lang, 'tag')}:** {card.tag}")
        lines.append("")
    return "\n".join(lines).rstrip()


def _md_quiz(questions: list[QuizQuestion], lang: str) -> str:
    lines = [f"# {_label(lang, 'quiz')}", ""]
    for index, question in enumerate(questions, start=1):
        lines.append(f"## {index}. {_one_line(question.question)}")
        lines.append("")
        for option_index, option in enumerate(question.options):
            lines.append(f"- {_option_letter(option_index)}. {option.strip()}")
        lines.append("")
        lines.append(f"**{_label(lang, 'answer')}:** {_answer_with_letter(question)}")
        lines.append("")
        lines.append(
            f"**{_label(lang, 'explanation')}:** {question.explanation.strip()}"
        )
        lines.append("")
    return "\n".join(lines).rstrip()


def _render_markdown(deck: Deck, mode: str, lang: str) -> str:
    if mode == "flashcard":
        return _md_flashcards(deck.flashcards, lang)
    if mode == "quiz":
        return _md_quiz(deck.quiz, lang)
    return _md_flashcards(deck.flashcards, lang) + "\n\n" + _md_quiz(deck.quiz, lang)


def _render_json(deck: Deck, mode: str) -> str:
    if mode == "flashcard":
        data = [card.model_dump() for card in deck.flashcards]
    elif mode == "quiz":
        data = [question.model_dump() for question in deck.quiz]
    else:
        data = {
            "flashcards": [card.model_dump() for card in deck.flashcards],
            "quiz": [question.model_dump() for question in deck.quiz],
        }
    return json.dumps(data, ensure_ascii=False, indent=2)


def _csv_rows(deck: Deck, mode: str) -> list[list[str]]:
    if mode == "flashcard":
        rows = [["front", "back", "tag"]]
        rows.extend([card.front, card.back, card.tag] for card in deck.flashcards)
        return rows
    rows = [["question", "option_a", "option_b", "option_c", "option_d", "answer", "explanation"]]
    for question in deck.quiz:
        options = list(question.options) + [""] * 4
        rows.append(
            [
                question.question,
                options[0],
                options[1],
                options[2],
                options[3],
                question.answer,
                question.explanation,
            ]
        )
    return rows


def _render_csv(deck: Deck, mode: str) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerows(_csv_rows(deck, mode))
    return buffer.getvalue().rstrip("\n")


def _tsv_text(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br>").replace("\t", " ")


def _anki_tag(text: str) -> str:
    return re.sub(r"\s+", "_", text.strip()) or "umum"


def _render_tsv(deck: Deck, mode: str) -> str:
    if mode == "flashcard":
        # Tanpa header agar bisa langsung diimpor ke Anki: front<TAB>back<TAB>tag.
        return "\n".join(
            f"{_tsv_text(card.front)}\t{_tsv_text(card.back)}\t{_anki_tag(card.tag)}"
            for card in deck.flashcards
        )
    rows = _csv_rows(deck, mode)
    return "\n".join("\t".join(_tsv_text(cell) for cell in row) for row in rows)


def render_deck(deck: Deck, *, mode: str, fmt: str, lang: str = "id") -> str:
    """Render Deck sesuai mode dan format. String hasil tanpa newline akhir."""
    if mode not in ("flashcard", "quiz", "both"):
        raise ValueError(f"Mode tidak didukung: {mode}")
    if fmt not in FORMATS:
        raise ValueError(f"Format tidak didukung: {fmt}")
    if lang not in _LABELS:
        raise ValueError(f"Bahasa tidak didukung: {lang}")

    if mode in ("flashcard", "both") and not deck.flashcards:
        raise RenderError("Tidak ada flashcard untuk dirender.")
    if mode in ("quiz", "both") and not deck.quiz:
        raise RenderError("Tidak ada soal kuis untuk dirender.")
    if mode == "both" and fmt in ("csv", "tsv"):
        raise RenderError(
            "Format csv/tsv tidak mendukung --mode both; gunakan --format md atau json."
        )

    if fmt == "md":
        return _render_markdown(deck, mode, lang)
    if fmt == "json":
        return _render_json(deck, mode)
    if fmt == "csv":
        return _render_csv(deck, mode)
    return _render_tsv(deck, mode)
