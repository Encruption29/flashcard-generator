from __future__ import annotations

import json
from typing import Any

import pytest
from google.genai import errors

from flashcard import web
from flashcard.web import (
    MAX_BODY_BYTES,
    MAX_INPUT_CHARS,
    MAX_NOTES_CHARS,
    RateLimiter,
    get_client_ip,
    handle_generate_request,
    handle_http_request,
    validate_payload,
)

CARD = {
    "front": "Apa fungsi mitokondria?",
    "back": "Menghasilkan ATP untuk sel.",
    "tag": "biologi",
}
QUESTION = {
    "question": "Organel mana yang menghasilkan ATP?",
    "options": ["Ribosom", "Mitokondria", "Lisosom", "Vakuola"],
    "answer": "Mitokondria",
    "explanation": "Mitokondria adalah tempat respirasi sel yang menghasilkan ATP.",
}
FLASHCARD_TEXT = json.dumps({"cards": [CARD]})
QUIZ_TEXT = json.dumps({"questions": [QUESTION]})
BOTH_TEXT = json.dumps({"flashcards": [CARD], "quiz": [QUESTION]})


def api_error(
    code: int,
    message: str = "boom",
    *,
    status: str = "ERROR",
    headers: dict[str, str] | None = None,
) -> errors.APIError:
    response = None
    if headers is not None:
        response = type("Resp", (), {"headers": headers})()
    payload = {"error": {"code": code, "message": message, "status": status}}
    return errors.APIError(code, payload, response=response)


class FakeResponse:
    def __init__(self, text: str | None = FLASHCARD_TEXT) -> None:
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


def fresh_limiter(**kwargs: Any) -> RateLimiter:
    return RateLimiter(**kwargs)


# ---------- validate_payload ----------


def test_validate_payload_accepts_valid_input() -> None:
    validated, failure = validate_payload(
        {
            "notes": "Fotosintesis mengubah cahaya menjadi energi kimia.",
            "mode": "quiz",
            "count": 5,
            "lang": "en",
            "tag": "  Biologi Bab 3  ",
            "model": "gemini-3.8-flash",
        }
    )
    assert failure is None
    assert validated is not None
    assert validated.notes == "Fotosintesis mengubah cahaya menjadi energi kimia."
    assert validated.mode == "quiz"
    assert validated.count == 5
    assert validated.lang == "en"
    assert validated.tag == "Biologi Bab 3"
    assert validated.model == "gemini-3.8-flash"
    assert validated.redactions == 0
    assert validated.truncated is False


def test_validate_payload_defaults() -> None:
    validated, failure = validate_payload({"notes": "Materi singkat."})
    assert failure is None
    assert validated is not None
    assert validated.mode == "flashcard"
    assert validated.count == 8
    assert validated.lang == "id"
    assert validated.model == "gemini-3.5-flash-lite"
    assert validated.tag is None


def test_validate_payload_blank_tag_becomes_none() -> None:
    validated, failure = validate_payload({"notes": "Materi.", "tag": "   "})
    assert failure is None
    assert validated is not None
    assert validated.tag is None


@pytest.mark.parametrize(
    "payload",
    [
        "bukan objek",
        None,
        [],
        {},
        {"notes": ""},
        {"notes": "   "},
        {"notes": 123},
        {"notes": "Materi", "mode": "essay"},
        {"notes": "Materi", "mode": 1},
        {"notes": "Materi", "count": 0},
        {"notes": "Materi", "count": 21},
        {"notes": "Materi", "count": True},
        {"notes": "Materi", "count": "5"},
        {"notes": "Materi", "lang": "fr"},
        {"notes": "Materi", "lang": 1},
        {"notes": "Materi", "model": "gemini-palsu"},
        {"notes": "Materi", "tag": 123},
        {"notes": "Materi", "tag": "x" * 51},
    ],
)
def test_validate_payload_rejects_invalid(payload: Any) -> None:
    validated, failure = validate_payload(payload)
    assert validated is None
    assert failure is not None
    status, body = failure
    assert status == 400
    assert body["ok"] is False
    assert body["error"]["code"] == "invalid_input"


def test_validate_payload_rejects_too_long_input() -> None:
    validated, failure = validate_payload({"notes": "x" * (MAX_INPUT_CHARS + 1)})
    assert validated is None
    assert failure is not None
    status, body = failure
    assert status == 400
    assert body["error"]["code"] == "too_large"
    assert body["error"]["field"] == "notes"


def test_validate_payload_truncates_notes_and_marks_truncated() -> None:
    raw = "a" * (MAX_NOTES_CHARS + 2500)
    validated, failure = validate_payload({"notes": raw})
    assert failure is None
    assert validated is not None
    assert len(validated.notes) == MAX_NOTES_CHARS
    assert validated.truncated is True
    assert validated.original_chars == len(raw)


def test_validate_payload_redacts_secrets() -> None:
    secret = "sk-" + "a" * 32
    github = "ghp_" + "b" * 30
    validated, failure = validate_payload(
        {"notes": f"Materi token={secret}\nAuthorization: Bearer {github}"}
    )
    assert failure is None
    assert validated is not None
    assert secret not in validated.notes
    assert github not in validated.notes
    assert "[REDACTED]" in validated.notes
    assert validated.redactions >= 1


# ---------- handle_generate_request ----------


def test_handle_generate_flashcard_success_and_exports() -> None:
    fake = FakeClient([FakeResponse(FLASHCARD_TEXT)])
    status, body = handle_generate_request(
        {"notes": "Mitokondria menghasilkan ATP.", "count": 1},
        client=fake,
        limiter=fresh_limiter(),
        sleep=no_sleep,
    )
    assert status == 200
    assert body["ok"] is True
    assert body["result"]["flashcards"][0]["front"] == CARD["front"]
    assert set(body["exports"]) == {"md", "json", "csv", "tsv"}
    assert "# Flashcards" in body["exports"]["md"]
    assert body["exports"]["csv"].startswith("front,back,tag\n")
    tsv_lines = body["exports"]["tsv"].splitlines()
    assert tsv_lines[0].startswith(f"{CARD['front']}\t{CARD['back']}\t")
    meta = body["meta"]
    assert meta["mode"] == "flashcard"
    assert meta["lang"] == "id"
    assert meta["model"] == "gemini-3.5-flash-lite"
    assert meta["flashcard_count"] == 1
    assert meta["quiz_count"] == 0
    assert meta["requested_count"] == 1
    assert meta["shortfall"] is False
    prompt = fake.models.calls[0]["contents"]
    assert "Mitokondria menghasilkan ATP." in prompt


def test_handle_generate_quiz_success() -> None:
    fake = FakeClient([FakeResponse(QUIZ_TEXT)])
    status, body = handle_generate_request(
        {"notes": "Mitokondria menghasilkan ATP.", "mode": "quiz", "count": 1},
        client=fake,
        limiter=fresh_limiter(),
        sleep=no_sleep,
    )
    assert status == 200
    assert body["meta"]["mode"] == "quiz"
    assert body["meta"]["quiz_count"] == 1
    assert body["result"]["flashcards"] == []
    assert "# Kuis" in body["exports"]["md"]
    assert body["exports"]["csv"].startswith(
        "question,option_a,option_b,option_c,option_d,answer,explanation\n"
    )
    assert json.loads(body["exports"]["json"])[0]["answer"] == "Mitokondria"


def test_handle_generate_both_success_and_limited_exports() -> None:
    fake = FakeClient([FakeResponse(BOTH_TEXT)])
    status, body = handle_generate_request(
        {"notes": "Mitokondria.", "mode": "both", "count": 1},
        client=fake,
        limiter=fresh_limiter(),
        sleep=no_sleep,
    )
    assert status == 200
    assert body["meta"]["flashcard_count"] == 1
    assert body["meta"]["quiz_count"] == 1
    assert set(body["exports"]) == {"md", "json"}
    assert "tsv" not in body["exports"]
    parsed = json.loads(body["exports"]["json"])
    assert set(parsed) == {"flashcards", "quiz"}


def test_handle_generate_applies_default_tag() -> None:
    fake = FakeClient([FakeResponse(FLASHCARD_TEXT)])
    status, body = handle_generate_request(
        {"notes": "Materi.", "count": 1, "tag": "Biologi Bab 3"},
        client=fake,
        limiter=fresh_limiter(),
        sleep=no_sleep,
    )
    assert status == 200
    assert body["result"]["flashcards"][0]["tag"] == "Biologi Bab 3"
    assert body["meta"]["tag"] == "Biologi Bab 3"


def test_handle_generate_marks_shortfall() -> None:
    fake = FakeClient([FakeResponse(FLASHCARD_TEXT)])
    status, body = handle_generate_request(
        {"notes": "Materi.", "count": 3},
        client=fake,
        limiter=fresh_limiter(),
        sleep=no_sleep,
    )
    assert status == 200
    assert body["meta"]["requested_count"] == 3
    assert body["meta"]["flashcard_count"] == 1
    assert body["meta"]["shortfall"] is True


def test_handle_generate_redacts_secret_before_prompt() -> None:
    secret = "ghp_" + "b" * 30
    fake = FakeClient([FakeResponse(FLASHCARD_TEXT)])
    status, body = handle_generate_request(
        {"notes": f"Materi bab 1 token={secret}", "count": 1},
        client=fake,
        limiter=fresh_limiter(),
        sleep=no_sleep,
    )
    assert status == 200
    assert body["meta"]["redactions"] == 1
    prompt = fake.models.calls[0]["contents"]
    assert secret not in prompt
    assert "[REDACTED]" in prompt


def test_handle_generate_marks_truncated_notes_in_prompt() -> None:
    fake = FakeClient([FakeResponse(FLASHCARD_TEXT)])
    notes = "x" * (MAX_NOTES_CHARS + 500)
    status, body = handle_generate_request(
        {"notes": notes, "count": 1},
        client=fake,
        limiter=fresh_limiter(),
        sleep=no_sleep,
    )
    assert status == 200
    assert body["meta"]["truncated"] is True
    assert body["meta"]["sent_chars"] == MAX_NOTES_CHARS
    prompt = fake.models.calls[0]["contents"]
    assert len(prompt) < MAX_NOTES_CHARS + 5_000


def test_handle_generate_validation_error_does_not_use_quota() -> None:
    limiter = fresh_limiter(per_ip_limit=1)
    fake = FakeClient([FakeResponse()])
    status, _ = handle_generate_request(
        {"notes": ""}, client=fake, limiter=limiter, sleep=no_sleep
    )
    assert status == 400
    status, _ = handle_generate_request(
        {"notes": "Materi."}, client=fake, limiter=limiter, sleep=no_sleep
    )
    assert status == 200
    assert len(fake.models.calls) == 1


def test_handle_generate_missing_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    status, body = handle_generate_request(
        {"notes": "Materi."}, limiter=fresh_limiter(), sleep=no_sleep
    )
    assert status == 503
    assert body["error"]["code"] == "not_configured"
    assert "belum dikonfigurasi" in body["error"]["message"]


def test_handle_generate_daily_quota() -> None:
    fake = FakeClient(
        [api_error(429, "GenerateRequestsPerDayPerProjectPerModel-FreeTier quota")]
    )
    status, body = handle_generate_request(
        {"notes": "Materi."}, client=fake, limiter=fresh_limiter(), sleep=no_sleep
    )
    assert status == 429
    assert body["error"]["code"] == "quota_exceeded"
    assert "15.00 WIB" in body["error"]["message"]


def test_handle_generate_maps_upstream_errors() -> None:
    fake = FakeClient([api_error(503, "unavailable")] * 3)
    status, body = handle_generate_request(
        {"notes": "Materi."}, client=fake, limiter=fresh_limiter(), sleep=no_sleep
    )
    assert status == 502
    assert body["error"]["code"] == "upstream_error"
    assert "Coba lagi" in body["error"]["message"]
    assert "unavailable" not in json.dumps(body)
    assert len(fake.models.calls) == 3


def test_handle_generate_upstream_429_maps_to_429() -> None:
    fake = FakeClient([api_error(429, "Too many requests")] * 3)
    status, body = handle_generate_request(
        {"notes": "Materi."}, client=fake, limiter=fresh_limiter(), sleep=no_sleep
    )
    assert status == 429
    assert body["error"]["code"] == "upstream_rate_limited"


def test_handle_generate_hides_invalid_key_detail() -> None:
    fake = FakeClient(
        [api_error(400, "API key not valid. Please pass a valid API key.")]
    )
    status, body = handle_generate_request(
        {"notes": "Materi."}, client=fake, limiter=fresh_limiter(), sleep=no_sleep
    )
    assert status == 503
    assert body["error"]["code"] == "service_unavailable"
    assert "API key" not in body["error"]["message"]


def test_handle_generate_empty_response_is_safe() -> None:
    fake = FakeClient([FakeResponse(None)])
    status, body = handle_generate_request(
        {"notes": "Materi."}, client=fake, limiter=fresh_limiter(), sleep=no_sleep
    )
    assert status == 502
    assert body["error"]["code"] == "upstream_error"


def test_handle_generate_generic_exception_is_safe(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def boom(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("rahasia internal")

    monkeypatch.setattr(web, "generate_deck", boom)
    status, body = handle_generate_request(
        {"notes": "Materi."}, limiter=fresh_limiter(), sleep=no_sleep
    )
    assert status == 500
    assert body["error"]["code"] == "internal_error"
    assert "rahasia internal" not in json.dumps(body)


# ---------- rate limiter ----------


def test_rate_limiter_per_ip_window() -> None:
    limiter = RateLimiter(per_ip_limit=2, window_seconds=60, daily_limit=100)
    assert limiter.check("1.1.1.1", now=100.0) == (True, None)
    assert limiter.check("1.1.1.1", now=101.0) == (True, None)
    assert limiter.check("1.1.1.1", now=102.0) == (False, "rate_limited")
    assert limiter.check("2.2.2.2", now=102.0) == (True, None)
    assert limiter.check("1.1.1.1", now=161.0) == (True, None)


def test_rate_limiter_daily_limit_resets_next_day() -> None:
    limiter = RateLimiter(per_ip_limit=10, window_seconds=60, daily_limit=2)
    day1 = 1_700_000_000.0
    assert limiter.check("a", now=day1) == (True, None)
    assert limiter.check("b", now=day1 + 1) == (True, None)
    assert limiter.check("c", now=day1 + 2) == (False, "daily_limit")
    assert limiter.check("c", now=day1 + 86_400) == (True, None)


def test_handle_generate_rate_limit_and_daily_limit() -> None:
    fake = FakeClient([FakeResponse(), FakeResponse()])
    limiter = fresh_limiter(per_ip_limit=1, daily_limit=5)
    first_status, _ = handle_generate_request(
        {"notes": "Materi."},
        client_ip="10.0.0.1",
        client=fake,
        limiter=limiter,
        sleep=no_sleep,
    )
    second_status, second_body = handle_generate_request(
        {"notes": "Materi."},
        client_ip="10.0.0.1",
        client=fake,
        limiter=limiter,
        sleep=no_sleep,
    )
    assert first_status == 200
    assert second_status == 429
    assert second_body["error"]["code"] == "rate_limited"
    assert len(fake.models.calls) == 1

    daily = fresh_limiter(per_ip_limit=10, daily_limit=1)
    status, _ = handle_generate_request(
        {"notes": "Materi."},
        client_ip="10.0.0.2",
        client=fake,
        limiter=daily,
        sleep=no_sleep,
    )
    assert status == 200
    status, body = handle_generate_request(
        {"notes": "Materi."},
        client_ip="10.0.0.3",
        client=fake,
        limiter=daily,
        sleep=no_sleep,
    )
    assert status == 429
    assert body["error"]["code"] == "daily_limit"


# ---------- HTTP adapter ----------


def test_get_client_ip_prefers_forwarded_header() -> None:
    headers = {
        "x-forwarded-for": "203.0.113.9, 10.0.0.1",
        "x-real-ip": "10.0.0.2",
    }
    assert get_client_ip(headers, "127.0.0.1") == "203.0.113.9"
    assert get_client_ip({"X-Real-IP": "198.51.100.7"}, "127.0.0.1") == "198.51.100.7"
    assert get_client_ip({}, "127.0.0.1") == "127.0.0.1"
    assert get_client_ip(None) == "unknown"


def test_handle_http_request_valid_post() -> None:
    fake = FakeClient([FakeResponse()])
    body = json.dumps({"notes": "Materi biologi."}).encode("utf-8")
    status, headers, raw = handle_http_request(
        "POST",
        "/api/generate",
        {"x-forwarded-for": "198.51.100.1"},
        body,
        client=fake,
        limiter=fresh_limiter(),
        sleep=no_sleep,
    )
    assert status == 200
    assert headers["Content-Type"].startswith("application/json")
    assert headers["Cache-Control"] == "no-store"
    assert headers["X-Content-Type-Options"] == "nosniff"
    data = json.loads(raw.decode("utf-8"))
    assert data["ok"] is True
    assert data["result"]["flashcards"][0]["front"] == CARD["front"]


def test_handle_http_request_query_string_ok() -> None:
    fake = FakeClient([FakeResponse()])
    status, _, _ = handle_http_request(
        "POST",
        "/api/generate?x=1",
        {},
        json.dumps({"notes": "Materi."}).encode(),
        client=fake,
        limiter=fresh_limiter(),
        sleep=no_sleep,
    )
    assert status == 200


def test_handle_http_request_errors() -> None:
    limiter = fresh_limiter()

    status, headers, raw = handle_http_request(
        "GET", "/api/generate", {}, b"", limiter=limiter
    )
    assert status == 405
    assert headers["Allow"] == "POST"
    assert json.loads(raw)["error"]["code"] == "method_not_allowed"

    status, _, raw = handle_http_request(
        "POST", "/lain", {}, b"{}", limiter=limiter
    )
    assert status == 404
    assert json.loads(raw)["error"]["code"] == "not_found"

    status, _, raw = handle_http_request(
        "POST",
        "/api/generate",
        {},
        b"x" * (MAX_BODY_BYTES + 1),
        limiter=limiter,
    )
    assert status == 413
    assert json.loads(raw)["error"]["code"] == "payload_too_large"

    for bad in (b"", b"bukan json", b"\xff\xfe"):
        status, _, raw = handle_http_request(
            "POST", "/api/generate", {}, bad, limiter=limiter
        )
        assert status == 400
        assert json.loads(raw)["error"]["code"] == "invalid_json"


def test_handle_http_request_uses_forwarded_ip_for_limit() -> None:
    limiter = fresh_limiter(per_ip_limit=1)
    fake = FakeClient([FakeResponse(), FakeResponse()])
    payload = json.dumps({"notes": "Materi."}).encode()
    status_a, _, _ = handle_http_request(
        "POST",
        "/api/generate",
        {"x-forwarded-for": "198.51.100.10"},
        payload,
        client=fake,
        limiter=limiter,
        sleep=no_sleep,
    )
    status_b, _, _ = handle_http_request(
        "POST",
        "/api/generate",
        {"x-forwarded-for": "198.51.100.20"},
        payload,
        client=fake,
        limiter=limiter,
        sleep=no_sleep,
    )
    status_c, _, raw_c = handle_http_request(
        "POST",
        "/api/generate",
        {"x-forwarded-for": "198.51.100.10"},
        payload,
        client=fake,
        limiter=limiter,
        sleep=no_sleep,
    )
    assert status_a == 200
    assert status_b == 200
    assert status_c == 429
    assert json.loads(raw_c)["error"]["code"] == "rate_limited"


def test_api_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert web.api_configured() is False
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    assert web.api_configured() is True
