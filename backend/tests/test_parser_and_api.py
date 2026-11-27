"""Tests for rule-based voice parser, safety guardrails, and FastAPI endpoints."""

from __future__ import annotations

import os
import pytest
from fastapi.testclient import TestClient

from backend.app.database import create_tables, init_engine
from backend.app.main import create_app
from backend.app.parser import ParsedVoiceIntent, parse_voice_utterance, parse_with_rules


def test_rule_parser_setup_hindi_hinglish():
    res = parse_with_rules("Telma 40, one tablet at 8:00, after breakfast, daily", confidence=0.92)
    assert res.intent == "setup_medicine"
    assert res.medicine_query == "Telma"
    assert res.strength == "40"
    assert res.times == ["08:00"]
    assert res.food_instruction == "after breakfast"
    assert res.dose == 1


def test_rule_parser_does_not_guess_missing_setup_details():
    res = parse_with_rules("Telma forty, subah nashte ke baad, roz", confidence=0.92)
    assert res.intent == "setup_incomplete"
    assert set(res.missing_setup_fields) == {"dose", "exact time"}


def test_gemini_cannot_fill_missing_regimen_details(monkeypatch):
    from backend.app import parser

    monkeypatch.setattr(
        parser,
        "parse_with_gemini_if_available",
        lambda **_: ParsedVoiceIntent(
            intent="setup_medicine",
            medicine_query="Dolo",
            strength="650",
            dose=1,
            times=["08:00"],
            food_instruction="after breakfast",
        ),
    )
    res = parse_voice_utterance("Add the new medicine", 0.95, [])
    assert res.intent == "setup_incomplete"
    assert set(res.missing_setup_fields) == {"name", "strength", "dose", "exact time", "food instruction"}


def test_rule_parser_noise_low_confidence_never_guesses():
    res = parse_with_rules("Telma le li", confidence=0.35)
    assert res.intent == "noise_unclear"


def test_rule_parser_medical_advice_guardrail():
    res = parse_with_rules("Should I stop this tablet?", confidence=0.95)
    assert res.intent == "medical_advice"

    res_hi = parse_with_rules("Kya main yeh dawai band kar doon?", confidence=0.95)
    assert res_hi.intent == "medical_advice"


def test_rule_parser_language_switch():
    res = parse_with_rules("Hindi mein boliye", confidence=0.9)
    assert res.intent == "set_language"
    assert res.target_language == "hi"


def test_rule_parser_refill_stock():
    res = parse_with_rules("Is patte mein 10 goli bachi hain", confidence=0.9)
    assert res.intent == "refill_stock"
    assert res.stock_count == 10


def test_api_end_to_end_works_with_no_gemini_key(tmp_path, monkeypatch):
    db_file = tmp_path / "test_khayal.db"
    monkeypatch.setenv("KHAYAL_DB_PATH", str(db_file))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    init_engine(f"sqlite:///{db_file}")
    create_tables()

    app = create_app()
    client = TestClient(app)

    # Health shows ai_enabled=False when no key
    health = client.get("/api/health").json()
    assert health["status"] == "ok"
    assert health["ai_enabled"] is False

    # Load demo data (Kamla, 72, 4 meds)
    demo_res = client.post("/api/demo/load")
    assert demo_res.status_code == 200
    assert demo_res.json()["medicines_count"] == 4

    # Setup new medicine -> requires clear yes before saving
    v1 = client.post(
        "/api/voice/process",
        json={"transcript": "Dolo 650, one tablet raat 9 baje, khane ke baad, roz", "confidence": 0.92},
    ).json()
    assert v1["needs_confirmation"] is True
    assert v1["ask_strip_photo"] is True
    assert v1["pending_setup"]["name"] == "Dolo"
    # Not saved yet!
    assert len(client.get("/api/medicines").json()) == 4

    invalid_manual_create = client.post("/api/medicines", json={"name": "Unknown"})
    assert invalid_manual_create.status_code == 422

    # Confirm with haan -> now saved
    v2 = client.post(
        "/api/voice/process",
        json={"transcript": "Haan", "confidence": 0.95, "pending_setup": v1["pending_setup"]},
    ).json()
    assert v2["intent"] == "medicine_saved"
    assert len(client.get("/api/medicines").json()) == 5

    client.post(
        "/api/medicines",
        json={
            "name": "Telsar",
            "strength": "40",
            "dose": 1,
            "times": ["08:00"],
            "food_instruction": "after breakfast",
            "stock_count": 10,
        },
    )
    ambiguous = client.post(
        "/api/voice/process",
        json={"transcript": "Tel le li", "confidence": 0.92},
    ).json()
    assert ambiguous["intent"] == "disambiguate_medicine"
    assert set(ambiguous["candidates"]) == {"Telma", "Telsar"}

    incomplete = client.post(
        "/api/voice/process",
        json={"transcript": "Aspirin 75, subah, roz", "confidence": 0.92},
    ).json()
    assert incomplete["intent"] == "setup_incomplete"
    assert incomplete["pending_setup"] is None
    assert "save nahi hua" in incomplete["reply_text"]
    assert len(client.get("/api/medicines").json()) == 6

    # Hinglish BP wali tablet le li -> matches Telma and decrements stock
    v3 = client.post(
        "/api/voice/process",
        json={"transcript": "BP wali tablet le li", "confidence": 0.91},
    ).json()
    assert v3["intent"] == "dose_taken"

    # Questions: due today, finishing soon, last night
    q1 = client.post("/api/voice/process", json={"transcript": "What medicines are due today?", "confidence": 0.9}).json()
    assert q1["intent"] == "query_today_due"
    q2 = client.post("/api/voice/process", json={"transcript": "Which tablet is finishing soon?", "confidence": 0.9}).json()
    assert q2["intent"] == "query_finishing_soon"
    assert "Metformin" in q2["reply_text"]
    q3 = client.post("/api/voice/process", json={"transcript": "Was last night's tablet taken?", "confidence": 0.9}).json()
    assert q3["intent"] == "query_last_night"

    # Medical advice guardrail -> offers to message son -> yes creates outbox item
    m1 = client.post("/api/voice/process", json={"transcript": "Should I stop Ecosprin?", "confidence": 0.9}).json()
    assert m1["intent"] == "medical_advice"
    assert m1["offer_message_son"] is True
    m2 = client.post(
        "/api/voice/process",
        json={"transcript": "Haan bhej do", "confidence": 0.9, "pending_disambiguation": m1["pending_disambiguation"]},
    ).json()
    assert m2["intent"] == "family_messaged"

    outbox = client.get("/api/family/outbox").json()
    assert len(outbox) >= 1
    assert outbox[0]["wa_link"].startswith("https://wa.me/")
