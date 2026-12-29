from __future__ import annotations

import json
import re
from typing import Any

import pytest
from google.genai import errors

from flashcard.gemini import (
    BASE_DELAY,
    MAX_DELAY,
    FlashcardError,
    MissingAPIKeyError,
    QuotaExceededError,
    create_client,
    generate_deck,
    get_api_key,
    is_daily_quota,
    is_retryable,
    retry_call,
)
from flashcard.loaders import ImageInput
from flashcard.prompts import DEFAULT_MODEL, SYSTEM_INSTRUCTION
from flashcard.schema import (
    BothResponse,
    FlashcardResponse,
    QuizResponse,
)

CARD = {"front": "Apa fungsi mitokondria?", "back": "Menghasilkan ATP.", "tag": "biologi"}
QUESTION = {
    "question": "Organel mana yang menghasilkan ATP?",
    "options": ["Ribosom", "Mitokondria", "Lisosom", "Vakuola"],
    "answer": "Mitokondria",
    "explanation": "Mitokondria tempat respirasi sel.",
}

FLASHCARD_JSON = json.dumps({"cards": [CARD, dict(CARD, front="Tanya dua"), dict(CARD, front="Tanya tiga")]})
QUIZ_JSON = json.dumps({"questions": [QUESTION]})
BOTH_JSON = json.dumps({"flashcards": [CARD], "quiz": [QUESTION]})


def api_error(
    code: int, message: str = "boom", *, status: str = "ERROR", headers: dict[str, str] | None = None
) -> errors.APIError:
    response = None
    if headers is not None:
        response = type("Resp", (), {"headers": headers})()
    payload = {"error": {"code": code, "message": message, "status": status}}
    return errors.APIError(code, payload, response=response)


class FakeResponse:
    def __init__(self, text: str | None = FLASHCARD_JSON) -> None:
        self.text = text


class FakeModels:
    def __init__(self, outcomes: list[Any]) -> None:
        self.outcomes = outcomes
        self.calls: list[dict[str, Any]] = []

    def generate_content(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


class FakeClient:
    def __init__(self, outcomes: list[Any]) -> None:
        self.models = FakeModels(outcomes)


def no_sleep(_: float) -> None:
    return None


def test_get_api_key_missing_and_present(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(MissingAPIKeyError):
        get_api_key()
    monkeypatch.setenv("GEMINI_API_KEY", "  test-key  ")
    assert get_api_key() == "test-key"


def test_create_client_without_network() -> None:
    client = create_client("test-key")
    assert client is not None


def test_generate_flashcard_success_and_config() -> None:
    fake = FakeClient([FakeResponse()])
    deck = generate_deck(
        mode="flashcard",
        count=2,
        notes="Fotosintesis adalah proses tumbuhan.",
        lang="id",
        model="gemini-contoh",
        client=fake,
        sleep=no_sleep,
    )
    assert len(deck.flashcards) == 2
    assert deck.quiz == []
    call = fake.models.calls[0]
    assert call["model"] == "gemini-contoh"
    assert "Fotosintesis adalah proses tumbuhan." in call["contents"]
    config = call["config"]
    assert config.response_mime_type == "application/json"
    assert config.response_schema is FlashcardResponse
    assert config.system_instruction == SYSTEM_INSTRUCTION
    assert config.temperature == 0.3


def test_generate_default_model_and_trim(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeClient([FakeResponse()])
    deck = generate_deck(
        mode="flashcard", count=2, notes="catatan", client=fake, sleep=no_sleep
    )
    assert fake.models.calls[0]["model"] == DEFAULT_MODEL
    assert len(deck.flashcards) == 2


def test_generate_quiz_and_both() -> None:
    fake_quiz = FakeClient([FakeResponse(QUIZ_JSON)])
    quiz_deck = generate_deck(
        mode="quiz", count=1, notes="catatan", client=fake_quiz, sleep=no_sleep
    )
    assert quiz_deck.flashcards == []
    assert len(quiz_deck.quiz) == 1
    assert fake_quiz.models.calls[0]["config"].response_schema is QuizResponse

    fake_both = FakeClient([FakeResponse(BOTH_JSON)])
    both_deck = generate_deck(
        mode="both", count=5, notes="catatan", client=fake_both, sleep=no_sleep
    )
    assert len(both_deck.flashcards) == 1
    assert len(both_deck.quiz) == 1
    assert fake_both.models.calls[0]["config"].response_schema is BothResponse


def test_generate_default_tag() -> None:
    fake = FakeClient([FakeResponse(json.dumps([CARD]))])
    deck = generate_deck(
        mode="flashcard",
        count=1,
        notes="catatan",
        tag="biologi sel",
        client=fake,
        sleep=no_sleep,
    )
    assert deck.flashcards[0].tag == "biologi sel"
    assert "biologi sel" in fake.models.calls[0]["contents"]


def test_generate_with_image_parts() -> None:
    fake = FakeClient([FakeResponse()])
    image = ImageInput(data=b"gambar-palsu", mime_type="image/png", name="foto.png")
    deck = generate_deck(
        mode="flashcard",
        count=1,
        notes=None,
        images=[image],
        client=fake,
        sleep=no_sleep,
    )
    assert len(deck.flashcards) == 1
    contents = fake.models.calls[0]["contents"]
    assert isinstance(contents, list)
    assert len(contents) == 2
    assert isinstance(contents[0], str)
    assert contents[1].inline_data.mime_type == "image/png"
    assert contents[1].inline_data.data == b"gambar-palsu"


def test_generate_without_input_raises() -> None:
    fake = FakeClient([])
    with pytest.raises(FlashcardError, match="Tidak ada catatan"):
        generate_deck(mode="flashcard", count=1, notes="   ", client=fake, sleep=no_sleep)


def test_generate_missing_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(MissingAPIKeyError):
        generate_deck(mode="flashcard", count=1, notes="catatan", sleep=no_sleep)


def test_generate_retries_503_then_success() -> None:
    sleeps: list[float] = []
    fake = FakeClient([api_error(503, "unavailable"), FakeResponse()])
    deck = generate_deck(
        mode="flashcard",
        count=1,
        notes="catatan",
        client=fake,
        sleep=sleeps.append,
    )
    assert len(deck.flashcards) == 1
    assert len(fake.models.calls) == 2
    assert sleeps == [BASE_DELAY]


def test_generate_daily_quota_not_retried() -> None:
    fake = FakeClient(
        [api_error(429, "GenerateRequestsPerDayPerProjectPerModel-FreeTier quota exceeded")]
    )
    sleeps: list[float] = []
    with pytest.raises(QuotaExceededError, match="Kuota harian"):
        generate_deck(
            mode="flashcard",
            count=1,
            notes="catatan",
            client=fake,
            sleep=sleeps.append,
        )
    assert sleeps == []
    assert len(fake.models.calls) == 1


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (api_error(401, "unauthorized"), "ditolak (401)"),
        (api_error(403, "forbidden"), "ditolak (403)"),
        (api_error(400, "API key not valid. Please pass a valid API key."), "tidak valid"),
        (api_error(400, "invalid argument"), "Permintaan ditolak Gemini (400)"),
        (api_error(404, "models/x is not found"), "tidak ditemukan"),
        (api_error(500, "internal"), "Server Gemini sedang bermasalah (500)"),
        (TimeoutError("timed out"), "Gagal terhubung"),
        (ValueError("aneh"), "Gagal memanggil Gemini"),
    ],
)
def test_generate_maps_api_errors(error: BaseException, expected: str) -> None:
    fake = FakeClient([error])
    with pytest.raises(FlashcardError, match=re.escape(expected)):
        generate_deck(
            mode="flashcard",
            count=1,
            notes="catatan",
            client=fake,
            sleep=no_sleep,
            max_attempts=1,
        )


def test_generate_404_mentions_model() -> None:
    fake = FakeClient([api_error(404, "models/xyz is not found")])
    with pytest.raises(FlashcardError) as excinfo:
        generate_deck(
            mode="flashcard",
            count=1,
            notes="catatan",
            model="gemini-xyz",
            client=fake,
            sleep=no_sleep,
            max_attempts=1,
        )
    assert "gemini-xyz" in str(excinfo.value)


def test_generate_redacts_token_in_error_detail() -> None:
    token = "AIza" + "B" * 30
    fake = FakeClient([api_error(400, f"bad request token {token}")])
    with pytest.raises(FlashcardError) as excinfo:
        generate_deck(
            mode="flashcard",
            count=1,
            notes="catatan",
            client=fake,
            sleep=no_sleep,
            max_attempts=1,
        )
    message = str(excinfo.value)
    assert token not in message
    assert "[REDACTED]" in message


@pytest.mark.parametrize("text", ["", "   ", None])
def test_generate_empty_response(text: str | None) -> None:
    fake = FakeClient([FakeResponse(text)])
    with pytest.raises(FlashcardError, match="kosong"):
        generate_deck(
            mode="flashcard", count=1, notes="catatan", client=fake, sleep=no_sleep
        )


def test_generate_invalid_format_response() -> None:
    fake = FakeClient([FakeResponse("bukan json")])
    with pytest.raises(FlashcardError, match="tidak sesuai format"):
        generate_deck(
            mode="flashcard", count=1, notes="catatan", client=fake, sleep=no_sleep
        )


def test_retry_call_success_first_try() -> None:
    calls: list[int] = []

    def func() -> str:
        calls.append(1)
        return "ok"

    assert retry_call(func, sleep=no_sleep) == "ok"
    assert len(calls) == 1


def test_retry_call_backoff_and_gives_up() -> None:
    sleeps: list[float] = []
    calls: list[int] = []

    def func() -> str:
        calls.append(1)
        raise api_error(503, "unavailable")

    with pytest.raises(errors.APIError):
        retry_call(func, max_attempts=3, sleep=sleeps.append)
    assert len(calls) == 3
    assert sleeps == [BASE_DELAY, BASE_DELAY * 2]


def test_retry_call_429_per_minute_retries() -> None:
    sleeps: list[float] = []
    outcomes = [api_error(429, "Resource exhausted, rate limit per minute"), "ok"]

    def func() -> str:
        outcome = outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    assert retry_call(func, sleep=sleeps.append) == "ok"
    assert sleeps == [BASE_DELAY]


def test_retry_call_honors_retry_after_and_caps() -> None:
    sleeps: list[float] = []
    outcomes = [
        api_error(429, "rate limit", headers={"Retry-After": "7"}),
        api_error(429, "rate limit", headers={"retry-after": "999"}),
        "ok",
    ]

    def func() -> str:
        outcome = outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    assert retry_call(func, max_attempts=3, sleep=sleeps.append) == "ok"
    assert sleeps == [7.0, MAX_DELAY]


def test_retry_call_invalid_retry_after_falls_back() -> None:
    sleeps: list[float] = []
    outcomes = [api_error(429, "rate limit", headers={"Retry-After": "nanti"}), "ok"]

    def func() -> str:
        outcome = outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    assert retry_call(func, sleep=sleeps.append) == "ok"
    assert sleeps == [BASE_DELAY]


def test_retry_call_non_retryable_immediate() -> None:
    sleeps: list[float] = []
    calls: list[int] = []

    def func() -> str:
        calls.append(1)
        raise api_error(400, "invalid argument")

    with pytest.raises(errors.APIError):
        retry_call(func, sleep=sleeps.append)
    assert len(calls) == 1
    assert sleeps == []


def test_retry_call_rejects_invalid_attempts() -> None:
    with pytest.raises(ValueError):
        retry_call(lambda: "ok", max_attempts=0, sleep=no_sleep)


def test_is_retryable() -> None:
    assert is_retryable(api_error(429, "rate limit"))
    assert is_retryable(api_error(500, "internal"))
    assert is_retryable(api_error(503, "unavailable"))
    assert not is_retryable(api_error(400, "invalid"))
    assert not is_retryable(api_error(401, "unauthorized"))
    assert not is_retryable(api_error(404, "not found"))
    assert is_retryable(TimeoutError("x"))
    assert is_retryable(ConnectionError("x"))
    assert not is_retryable(ValueError("x"))


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("GenerateRequestsPerDayPerProjectPerModel-FreeTier", True),
        ("Requests per day quota exceeded", True),
        ("daily quota reached", True),
        ("RPD limit", True),
        ("rate limit per minute", False),
        ("quota exceeded", False),
    ],
)
def test_is_daily_quota(message: str, expected: bool) -> None:
    assert is_daily_quota(api_error(429, message)) is expected
