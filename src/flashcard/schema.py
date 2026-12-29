"""Model data, skema jawaban Gemini, dan parser JSON yang toleran."""

from __future__ import annotations

import json
import re
from typing import Any

from pydantic import BaseModel, Field

MODES = ("flashcard", "quiz", "both")


class ResponseFormatError(ValueError):
    """Jawaban Gemini tidak sesuai format yang diminta."""


class Flashcard(BaseModel):
    front: str = Field(description="Pertanyaan atau prompt singkat di sisi depan kartu.")
    back: str = Field(description="Jawaban singkat dan jelas di sisi belakang kartu.")
    tag: str = Field(description="Topik singkat 1-3 kata untuk kartu ini.")


class QuizQuestion(BaseModel):
    question: str = Field(description="Pertanyaan pilihan ganda yang jelas.")
    options: list[str] = Field(
        description="Tepat 4 opsi jawaban yang berbeda dan masuk akal."
    )
    answer: str = Field(description="Harus persis sama dengan salah satu dari 4 opsi.")
    explanation: str = Field(description="Alasan singkat mengapa jawaban itu benar.")


class FlashcardResponse(BaseModel):
    """Wrapper agar Gemini mengembalikan objek JSON yang stabil."""

    cards: list[Flashcard]


class QuizResponse(BaseModel):
    questions: list[QuizQuestion]


class BothResponse(BaseModel):
    flashcards: list[Flashcard]
    quiz: list[QuizQuestion]


class Deck(BaseModel):
    flashcards: list[Flashcard] = Field(default_factory=list)
    quiz: list[QuizQuestion] = Field(default_factory=list)


def schema_for_mode(mode: str) -> type[BaseModel]:
    if mode == "flashcard":
        return FlashcardResponse
    if mode == "quiz":
        return QuizResponse
    if mode == "both":
        return BothResponse
    raise ValueError(f"Mode tidak didukung: {mode}")


def _extract_json(raw: str) -> Any:
    text = (raw or "").strip()
    if not text:
        raise ResponseFormatError("Respons Gemini kosong.")
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    decoder = json.JSONDecoder()
    for index, char in enumerate(text):
        if char not in "[{":
            continue
        try:
            value, _ = decoder.raw_decode(text[index:])
            return value
        except json.JSONDecodeError:
            continue
    raise ResponseFormatError("Respons Gemini bukan JSON yang valid.")


def _required_string(item: dict[str, Any], key: str, label: str) -> str:
    if key not in item:
        raise ResponseFormatError(f"{label} tidak memuat field '{key}'.")
    value = item[key]
    if not isinstance(value, str) or not value.strip():
        raise ResponseFormatError(f"Field '{key}' pada {label} harus string tidak kosong.")
    return value.strip()


def _parse_flashcard(item: Any, index: int) -> Flashcard:
    label = f"Flashcard ke-{index}"
    if not isinstance(item, dict):
        raise ResponseFormatError(f"{label} harus berupa objek JSON.")
    return Flashcard(
        front=_required_string(item, "front", label),
        back=_required_string(item, "back", label),
        tag=_required_string(item, "tag", label),
    )


def _parse_quiz(item: Any, index: int) -> QuizQuestion:
    label = f"Soal kuis ke-{index}"
    if not isinstance(item, dict):
        raise ResponseFormatError(f"{label} harus berupa objek JSON.")
    question = _required_string(item, "question", label)
    explanation = _required_string(item, "explanation", label)
    answer_raw = _required_string(item, "answer", label)

    if "options" not in item:
        raise ResponseFormatError(f"{label} tidak memuat field 'options'.")
    raw_options = item["options"]
    if not isinstance(raw_options, list):
        raise ResponseFormatError(f"Field 'options' pada {label} harus berupa array.")
    if len(raw_options) != 4:
        raise ResponseFormatError(f"{label} harus punya tepat 4 opsi jawaban.")
    options: list[str] = []
    for option in raw_options:
        if not isinstance(option, str) or not option.strip():
            raise ResponseFormatError(f"Setiap opsi pada {label} harus string tidak kosong.")
        options.append(option.strip())
    if len({option.casefold() for option in options}) != 4:
        raise ResponseFormatError(f"Opsi jawaban pada {label} tidak boleh duplikat.")

    if answer_raw in options:
        answer = answer_raw
    else:
        lowered = [option.casefold() for option in options]
        try:
            answer = options[lowered.index(answer_raw.casefold())]
        except ValueError as exc:
            raise ResponseFormatError(
                f"Field 'answer' pada {label} harus salah satu dari opsi."
            ) from exc

    return QuizQuestion(
        question=question,
        options=options,
        answer=answer,
        explanation=explanation,
    )


def _as_list(value: Any, label: str) -> list[Any]:
    if not isinstance(value, list):
        raise ResponseFormatError(f"{label} harus berupa array.")
    return value


def _items_for_mode(data: Any, mode: str) -> tuple[list[Any], list[Any]]:
    if mode == "flashcard":
        if isinstance(data, list):
            return data, []
        if isinstance(data, dict):
            for key in ("cards", "flashcards"):
                if key in data:
                    return _as_list(data[key], f"Field '{key}'"), []
        raise ResponseFormatError(
            "Respons flashcard harus berupa array atau objek dengan field 'cards'."
        )

    if mode == "quiz":
        if isinstance(data, list):
            return [], data
        if isinstance(data, dict):
            for key in ("questions", "quiz"):
                if key in data:
                    return [], _as_list(data[key], f"Field '{key}'")
        raise ResponseFormatError(
            "Respons kuis harus berupa array atau objek dengan field 'questions'."
        )

    if mode == "both":
        if not isinstance(data, dict):
            raise ResponseFormatError(
                "Respons mode both harus objek dengan field 'flashcards' dan 'quiz'."
            )
        cards = data.get("flashcards", data.get("cards"))
        quiz = data.get("quiz", data.get("questions"))
        if cards is None or quiz is None:
            raise ResponseFormatError(
                "Respons mode both harus memuat 'flashcards' dan 'quiz'."
            )
        return _as_list(cards, "Field 'flashcards'"), _as_list(quiz, "Field 'quiz'")

    raise ValueError(f"Mode tidak didukung: {mode}")


def parse_response(
    raw: str, *, mode: str = "flashcard", default_tag: str | None = None
) -> Deck:
    """Parse JSON Gemini (array/objek/fenced) dan validasi field wajibnya."""
    if mode not in MODES:
        raise ValueError(f"Mode tidak didukung: {mode}")
    raw_cards, raw_quiz = _items_for_mode(_extract_json(raw), mode)

    cards = [_parse_flashcard(item, i) for i, item in enumerate(raw_cards, start=1)]
    quiz = [_parse_quiz(item, i) for i, item in enumerate(raw_quiz, start=1)]

    tag = default_tag.strip() if default_tag else None
    if tag:
        cards = [card.model_copy(update={"tag": tag}) for card in cards]

    if mode == "flashcard" and not cards:
        raise ResponseFormatError("Gemini tidak mengembalikan flashcard apa pun.")
    if mode == "quiz" and not quiz:
        raise ResponseFormatError("Gemini tidak mengembalikan soal kuis apa pun.")
    if mode == "both" and (not cards or not quiz):
        raise ResponseFormatError(
            "Mode both harus menghasilkan flashcard dan kuis; salah satu kosong."
        )
    return Deck(flashcards=cards, quiz=quiz)


def trim_deck(deck: Deck, mode: str, count: int) -> Deck:
    """Batasi jumlah item sesuai permintaan dan buang bagian yang tidak diminta."""
    if mode not in MODES:
        raise ValueError(f"Mode tidak didukung: {mode}")
    return Deck(
        flashcards=list(deck.flashcards[:count]) if mode in ("flashcard", "both") else [],
        quiz=list(deck.quiz[:count]) if mode in ("quiz", "both") else [],
    )
