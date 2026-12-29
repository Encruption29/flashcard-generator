from __future__ import annotations

import json

import pytest

from flashcard.schema import (
    BothResponse,
    Deck,
    Flashcard,
    FlashcardResponse,
    QuizQuestion,
    QuizResponse,
    ResponseFormatError,
    parse_response,
    schema_for_mode,
    trim_deck,
)

CARD = {"front": "Apa fungsi mitokondria?", "back": "Menghasilkan ATP.", "tag": "biologi"}
QUESTION = {
    "question": "Organel mana yang menghasilkan ATP?",
    "options": ["Ribosom", "Mitokondria", "Lisosom", "Vakuola"],
    "answer": "Mitokondria",
    "explanation": "Mitokondria tempat respirasi sel.",
}


def test_parse_flashcard_array() -> None:
    deck = parse_response(json.dumps([CARD]))
    assert len(deck.flashcards) == 1
    card = deck.flashcards[0]
    assert card.front == CARD["front"]
    assert card.back == CARD["back"]
    assert card.tag == "biologi"
    assert deck.quiz == []


@pytest.mark.parametrize("key", ["cards", "flashcards"])
def test_parse_flashcard_object_wrapper(key: str) -> None:
    deck = parse_response(json.dumps({key: [CARD]}))
    assert deck.flashcards[0].front == CARD["front"]


def test_parse_fenced_json_and_surrounding_text() -> None:
    fenced = "```json\n" + json.dumps([CARD]) + "\n```"
    assert len(parse_response(fenced).flashcards) == 1
    prose = "Berikut hasilnya:\n" + json.dumps([CARD]) + "\nSemoga membantu."
    assert len(parse_response(prose).flashcards) == 1


def test_parse_default_tag_and_whitespace() -> None:
    raw = json.dumps([{"front": "  Q  ", "back": " A ", "tag": "lama"}])
    deck = parse_response(raw, default_tag="  biologi ")
    card = deck.flashcards[0]
    assert card.front == "Q"
    assert card.back == "A"
    assert card.tag == "biologi"


def test_default_tag_blank_is_ignored() -> None:
    deck = parse_response(json.dumps([CARD]), default_tag="   ")
    assert deck.flashcards[0].tag == "biologi"


@pytest.mark.parametrize("raw", ["", "   ", "bukan json", "[", "{}"])
def test_parse_flashcard_invalid_raw(raw: str) -> None:
    with pytest.raises(ResponseFormatError):
        parse_response(raw)


@pytest.mark.parametrize(
    "item",
    [
        "bukan objek",
        {"back": "B", "tag": "t"},
        {"front": "F", "tag": "t"},
        {"front": "F", "back": "B"},
        {"front": "", "back": "B", "tag": "t"},
        {"front": "F", "back": "   ", "tag": "t"},
        {"front": "F", "back": "B", "tag": 1},
    ],
)
def test_parse_flashcard_invalid_item(item: object) -> None:
    with pytest.raises(ResponseFormatError):
        parse_response(json.dumps([item]))


def test_parse_flashcard_empty_list_fails() -> None:
    with pytest.raises(ResponseFormatError):
        parse_response("[]")


def test_parse_flashcard_cards_not_list() -> None:
    with pytest.raises(ResponseFormatError):
        parse_response(json.dumps({"cards": "bukan list"}))


def test_parse_quiz_array_and_wrappers() -> None:
    for raw in (
        json.dumps([QUESTION]),
        json.dumps({"questions": [QUESTION]}),
        json.dumps({"quiz": [QUESTION]}),
    ):
        deck = parse_response(raw, mode="quiz")
        assert len(deck.quiz) == 1
        assert deck.flashcards == []
        assert deck.quiz[0].answer == "Mitokondria"


def test_parse_quiz_answer_case_insensitive() -> None:
    item = dict(QUESTION, answer="mitokondria")
    deck = parse_response(json.dumps({"questions": [item]}), mode="quiz")
    assert deck.quiz[0].answer == "Mitokondria"


@pytest.mark.parametrize(
    "patch",
    [
        {"options": ["A", "B", "C"]},
        {"options": ["A", "B", "C", "D", "E"]},
        {"options": ["A", "A", "C", "D"]},
        {"options": ["A", "B", "C", 4]},
        {"options": ["A", "B", "C", " "]},
        {"options": "A B C D"},
        {"answer": "Tidak ada"},
        {"answer": ""},
        {"question": ""},
        {"explanation": "  "},
    ],
)
def test_parse_quiz_invalid_item(patch: dict[str, object]) -> None:
    item = dict(QUESTION, **patch)
    with pytest.raises(ResponseFormatError):
        parse_response(json.dumps([item]), mode="quiz")


def test_parse_quiz_empty_list_fails() -> None:
    with pytest.raises(ResponseFormatError):
        parse_response("[]", mode="quiz")


def test_parse_both_mode() -> None:
    raw = json.dumps({"flashcards": [CARD], "quiz": [QUESTION]})
    deck = parse_response(raw, mode="both")
    assert len(deck.flashcards) == 1
    assert len(deck.quiz) == 1

    fallback = json.dumps({"cards": [CARD], "questions": [QUESTION]})
    deck = parse_response(fallback, mode="both")
    assert len(deck.flashcards) == 1
    assert deck.quiz[0].answer == "Mitokondria"


@pytest.mark.parametrize(
    "raw",
    [
        json.dumps([CARD]),
        json.dumps({"flashcards": [CARD]}),
        json.dumps({"quiz": [QUESTION]}),
        json.dumps({"flashcards": [], "quiz": [QUESTION]}),
        json.dumps({"flashcards": [CARD], "quiz": []}),
        json.dumps({"flashcards": "x", "quiz": [QUESTION]}),
    ],
)
def test_parse_both_mode_invalid(raw: str) -> None:
    with pytest.raises(ResponseFormatError):
        parse_response(raw, mode="both")


def test_unsupported_mode_raises_value_error() -> None:
    with pytest.raises(ValueError):
        parse_response("[]", mode="lain")


def test_schema_for_mode() -> None:
    assert schema_for_mode("flashcard") is FlashcardResponse
    assert schema_for_mode("quiz") is QuizResponse
    assert schema_for_mode("both") is BothResponse
    with pytest.raises(ValueError):
        schema_for_mode("lain")


def test_trim_deck() -> None:
    card = Flashcard(**CARD)
    question = QuizQuestion(**QUESTION)
    deck = Deck(flashcards=[card, card, card], quiz=[question, question])
    assert trim_deck(deck, "flashcard", 2).flashcards == [card, card]
    assert trim_deck(deck, "flashcard", 2).quiz == []
    quiz_only = trim_deck(deck, "quiz", 1)
    assert quiz_only.flashcards == []
    assert len(quiz_only.quiz) == 1
    both = trim_deck(deck, "both", 1)
    assert len(both.flashcards) == 1
    assert len(both.quiz) == 1
    with pytest.raises(ValueError):
        trim_deck(deck, "lain", 1)
