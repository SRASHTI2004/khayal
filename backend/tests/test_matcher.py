"""Tests for deterministic medicine name matching against user's saved list only."""

from __future__ import annotations

import pytest

from backend.app.matcher import match_saved_medicine
from backend.app.models import Medicine


def _med(id_: int, name: str, strength: str = "", aliases: str = "") -> Medicine:
    return Medicine(
        id=id_,
        name=name,
        strength=strength,
        dose=1,
        dose_unit="tablet",
        times_json='["08:00"]',
        food_instruction="after breakfast",
        stock_count=15,
        aliases=aliases,
        active=True,
    )


def test_matches_exact_saved_medicine():
    saved = [_med(1, "Telma", "40", "bp"), _med(2, "Metformin", "500", "sugar")]
    res = match_saved_medicine("Telma 40 le li", saved)
    assert res.status == "matched"
    assert res.medicine is not None
    assert res.medicine.name == "Telma"


def test_matches_hinglish_alias_on_saved_list():
    saved = [_med(1, "Telma", "40", "bp, blood pressure"), _med(2, "Thyronorm", "50", "thyroid")]
    res = match_saved_medicine("BP wali tablet le li", saved)
    assert res.status == "matched"
    assert res.medicine is not None
    assert res.medicine.name == "Telma"


def test_never_matches_unsaved_medicine():
    saved = [_med(1, "Telma", "40")]
    res = match_saved_medicine("Crocin le li", saved)
    assert res.status == "not_found"
    assert res.medicine is None


def test_detects_ambiguous_similar_names_telma_and_telsar():
    saved = [_med(1, "Telma", "40"), _med(2, "Telsar", "40")]
    res = match_saved_medicine("Tel wali goli le li", saved)
    assert res.status == "ambiguous"
    names = {m.name for m in res.candidates}
    assert names == {"Telma", "Telsar"}


def test_fuzzy_phonetic_accent_match():
    saved = [_med(1, "Thyronorm", "50"), _med(2, "Ecosprin", "75")]
    res = match_saved_medicine("Thyronarm khayi", saved)
    assert res.status == "matched"
    assert res.medicine is not None
    assert res.medicine.name == "Thyronorm"
