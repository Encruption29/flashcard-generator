from __future__ import annotations

import pytest

from flashcard.prompts import SYSTEM_INSTRUCTION, build_prompt


def test_flashcard_prompt() -> None:
    prompt = build_prompt(mode="flashcard", count=7, notes="Fotosintesis adalah proses tumbuhan.")
    assert "Buat 7 flashcard" in prompt
    assert "Bahasa Indonesia" in prompt
    assert "<<<MULAI CATATAN>>>" in prompt
    assert "<<<AKHIR CATATAN>>>" in prompt
    assert "Fotosintesis adalah proses tumbuhan." in prompt
    assert '"front"' in prompt and '"back"' in prompt and '"tag"' in prompt
    assert "Flashcard:" in prompt
    assert "Kuis:" not in prompt


def test_quiz_prompt_english() -> None:
    prompt = build_prompt(mode="quiz", count=5, lang="en", notes="Mitochondria make ATP.")
    assert "Buat 5 soal kuis" in prompt
    assert "English" in prompt
    assert "tepat 4 opsi" in prompt
    assert '"options"' in prompt and '"answer"' in prompt and '"explanation"' in prompt
    assert "Flashcard:" not in prompt


def test_both_prompt_with_tag() -> None:
    prompt = build_prompt(mode="both", count=3, notes="Isi", default_tag="biologi")
    assert "Buat 3 flashcard DAN 3 soal kuis" in prompt
    assert '"flashcards"' in prompt and '"quiz"' in prompt
    assert "persis: biologi" in prompt


def test_prompt_image_only() -> None:
    prompt = build_prompt(mode="flashcard", count=4, notes=None, has_images=True)
    assert "Materi ada pada gambar" in prompt
    assert "Gambar yang dilampirkan" in prompt
    assert "<<<MULAI CATATAN>>>" not in prompt


def test_prompt_blank_notes_treated_as_missing() -> None:
    prompt = build_prompt(mode="flashcard", count=4, notes="   ", has_images=True)
    assert "Materi ada pada gambar" in prompt


@pytest.mark.parametrize(
    "kwargs",
    [
        {"mode": "lain"},
        {"lang": "fr"},
        {"count": 0},
        {"count": -3},
    ],
)
def test_prompt_invalid_args(kwargs: dict[str, object]) -> None:
    base: dict[str, object] = {"mode": "flashcard", "count": 3, "notes": "Isi"}
    base.update(kwargs)
    with pytest.raises(ValueError):
        build_prompt(**base)  # type: ignore[arg-type]


def test_system_instruction_mentions_json_and_injection() -> None:
    assert "JSON" in SYSTEM_INSTRUCTION
    assert "bukan" in SYSTEM_INSTRUCTION
