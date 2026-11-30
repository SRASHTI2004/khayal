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


def test_rule_parser_accepts_explicit_devanagari_schedule():
    result = parse_with_rules("डोलो ६५०, एक गोली रात ९ बजे, खाने के बाद, रोज़")
    assert result.intent == "setup_medicine"
    assert (result.medicine_query, result.strength, result.dose) == ("डोलो", "650", 1)
    assert result.times == ["21:00"]
    assert result.food_instruction == "after meals"


def test_rule_parser_does_not_guess_missing_setup_details():
    res = parse_with_rules("Telma forty, subah nashte ke baad, roz", confidence=0.92)
    assert res.intent == "setup_incomplete"
    assert set(res.missing_setup_fields) == {"dose", "exact time"}


def test_setup_rejects_invalid_times_and_preserves_each_explicit_daypart():
    for time in ["25:99", "9 baje", "subah 8 baje twice daily"]:
        assert "exact time" in parse_with_rules(f"Dolo 650, one tablet {time} after food").missing_setup_fields
    mixed = parse_with_rules("Dolo 650, one tablet subah 8 baje aur raat 9 baje after food")
    assert mixed.times == ["08:00", "21:00"]
    assert parse_with_rules("Dolo 650, one tablet at 12 am after food").times == ["00:00"]
    assert "dose" in parse_with_rules("Dolo 650, 15 tablets at 09:00 after food").missing_setup_fields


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


def test_rule_parser_requires_an_unambiguous_confirmation():
    for transcript in ["Yes, don't save", "No, okay", "Will you save it?"]:
        assert not parse_with_rules(transcript, has_pending_setup=True).intent.startswith("confirm_")
    assert parse_with_rules("हाँ।", has_pending_setup=True).intent == "confirm_yes"
    assert parse_with_rules("नहीं।", has_pending_setup=True).intent == "confirm_no"
    assert parse_with_rules("I haven't taken Telma", has_active_reminder=True).intent == "unknown"
    assert parse_with_rules("Telma नहीं ली", has_active_reminder=True).intent == "unknown"
    assert parse_with_rules("हाँ", has_active_reminder=True).intent == "unknown"
    assert parse_with_rules("ले ली।", has_active_reminder=True).intent == "dose_taken"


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

    invalid_draft = client.post("/api/voice/process", json={"transcript": "Haan", "pending_setup": {"name": "Dolo"}})
    assert invalid_draft.status_code == 422
    mixed_reply = client.post(
        "/api/voice/process", json={"transcript": "Yes, don't save", "pending_setup": v1["pending_setup"]}
    ).json()
    assert mixed_reply["needs_confirmation"]
    assert len(client.get("/api/medicines").json()) == 4

    invalid_manual_create = client.post("/api/medicines", json={"name": "Unknown"})
    assert invalid_manual_create.status_code == 422

    next_dose = client.post("/api/voice/process", json={"transcript": "When is my next medicine due?"}).json()
    assert next_dose["intent"] == "query_next_dose"
    assert "Telma" in next_dose["reply_text"]
    before = client.get("/api/medicines").json()
    stock = client.post("/api/voice/process", json={"transcript": "How many tablets of Telma 40 are left?"}).json()
    assert stock["intent"] == "query_stock"
    assert "Telma" in stock["reply_text"]
    client.post("/api/voice/process", json={"transcript": "Does Telma 40 have stock left?"})
    assert client.get("/api/medicines").json() == before
    double = client.post("/api/voice/process", json={"transcript": "Should I take a double dose?"}).json()
    assert double["intent"] == "medical_advice"

    # Confirm with haan -> now saved
    v2 = client.post(
        "/api/voice/process",
        json={"transcript": "Haan", "confidence": 0.95, "pending_setup": v1["pending_setup"]},
    ).json()
    assert v2["intent"] == "medicine_saved"
    saved = client.get("/api/medicines").json()
    assert len(saved) == 5
    dolo = next(m for m in saved if m["name"] == "Dolo")
    assert client.patch(f"/api/medicines/{dolo['id']}", json={"times": ["21:30"]}).status_code == 200
    doses = [d for d in client.get("/api/today").json()["events"] if d["medicine_id"] == dolo["id"]]
    assert [(d["scheduled_time"], d["status"]) for d in doses] == [("21:30", "pending")]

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
    assert incomplete["pending_setup"]["name"] == "Aspirin"
    assert set(incomplete["extra"]["missing_fields"]) == {"dose", "exact time", "food instruction"}
    assert len(client.get("/api/medicines").json()) == 6

    assert client.post("/api/demo/clock", json={"minutes": 1}).status_code == 200
    telma = next(d for d in client.get("/api/today").json()["events"] if d["medicine_name"] == "Telma")
    for transcript in ["Randompill le li", "Telma 20 le li", "I haven't taken Telma", "Maybe I took Telma", "Yes"]:
        uncertain = client.post(
            "/api/voice/process", json={"transcript": transcript, "active_dose_event_id": telma["id"]}
        ).json()
        assert uncertain["intent"] in {"medicine_not_found", "unknown"}
    unchanged = next(d for d in client.get("/api/today").json()["events"] if d["id"] == telma["id"])
    assert unchanged["status"] == telma["status"] == "due"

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
