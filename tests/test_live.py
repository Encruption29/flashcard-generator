"""Smoke test live — hanya jalan jika RUN_LIVE_TESTS=1 dan API key tersedia."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from dotenv import load_dotenv

from flashcard.gemini import generate_deck

SAMPLE_NOTES = """\
Fotosintesis adalah proses tumbuhan mengubah cahaya matahari, air, dan karbon
dioksida menjadi glukosa dan oksigen. Proses ini terjadi di kloroplas dan
memakai klorofil untuk menangkap energi cahaya. Respirasi sel menghasilkan ATP
di mitokondria.
"""


def test_live_gemini_smoke() -> None:
    if os.getenv("RUN_LIVE_TESTS") != "1":
        pytest.skip("set RUN_LIVE_TESTS=1 untuk menjalankan live test")
    load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)
    if not os.getenv("GEMINI_API_KEY"):
        pytest.skip("GEMINI_API_KEY tidak tersedia")

    deck = generate_deck(mode="flashcard", count=3, notes=SAMPLE_NOTES, lang="id")
    assert 1 <= len(deck.flashcards) <= 3
    for card in deck.flashcards:
        assert card.front.strip()
        assert card.back.strip()
        assert card.tag.strip()
    assert deck.quiz == []
