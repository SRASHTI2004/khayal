"""Release regressions for multilingual, no-key voice and reminder state."""

import pytest
from fastapi.testclient import TestClient

from backend.app.database import create_tables, init_engine
from backend.app.main import create_app
from backend.app.parser import parse_with_rules
from backend.app.spoken import spoken_time


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    database = tmp_path / "voice.db"
    init_engine(f"sqlite:///{database}")
    create_tables()
    api = TestClient(create_app())
    assert api.get("/api/health").json() == {"status": "ok", "ai_enabled": False}
    assert api.post("/api/demo/load").is_success
    return api


def voice(client, text, **fields):
    response = client.post("/api/voice/process", json={"transcript": text, "confidence": 1, **fields})
    assert response.is_success, response.text
    return response.json()


def advance(client, minutes):
    answer = client.post("/api/demo/clock", json={"minutes": minutes})
    assert answer.is_success
    return answer.json()


def doses(client):
    return client.get("/api/today").json()["events"]


@pytest.mark.parametrize(("utterance", "intent"), [
    ("आज मुझे कौन सी दवाइयाँ लेनी हैं?", "query_today_due"),
    ("Aaj meri kaun kaun si medicines hain", "query_today_schedule"),
    ("Which medicines are still due today?", "query_today_due"),
    ("मेरी अगली दवाई कब है", "query_next_dose"),
    ("Agli dose ka time kab hai", "query_next_dose"),
    ("Kaunsi tablet khatam hone wali hai", "query_finishing_soon"),
    ("Metformin की कितनी गोलियां बची हैं", "query_stock"),
    ("क्या मैं आज बी पी की दो गोलियां ले सकती हूँ", "medical_advice"),
    ("Kya main double dose le sakta hoon", "medical_advice"),
    ("Could I stop taking Telma?", "medical_advice"),
])
def test_natural_intents(utterance, intent):
    assert parse_with_rules(utterance, 1).intent == intent


@pytest.mark.parametrize(("canonical", "hi", "en"), [
    ("08:00", "सुबह आठ बजे", "eight in the morning"),
    ("08:30", "सुबह साढ़े आठ बजे", "eight thirty in the morning"),
    ("14:15", "दोपहर सवा दो बजे", "two fifteen in the afternoon"),
    ("18:45", "शाम पौने सात बजे", "six forty-five in the evening"),
    ("21:30", "रात के साढ़े नौ बजे", "nine thirty at night"),
    ("00:00", "रात बारह बजे", "midnight"),
    ("12:00", "दोपहर बारह बजे", "noon"),
])
def test_spoken_clock(canonical, hi, en):
    assert spoken_time(canonical, "hi") == hi
    assert spoken_time(canonical, "en") == en


def test_language_persistence_and_safety(client):
    assert client.patch("/api/profile", json={"preferred_language": "en"}).is_success
    assert client.get("/api/profile").json()["preferred_language"] == "en"
    answer = voice(client, "मेरी अगली दवा कब लेनी है")
    assert answer["reply_lang"] == "en"
    assert "eight in the morning" in answer["spoken_text"]
    assert client.patch("/api/profile", json={"preferred_language": "hi"}).is_success
    answer = voice(client, "Can I take a double dose of Telma?")
    assert answer["reply_lang"] == "hi"
    assert "डॉक्टर" in answer["spoken_text"]
    assert not any(dose["status"] == "taken" and dose["medicine_name"] == "Telma" for dose in doses(client))
    assert client.patch("/api/profile", json={"preferred_language": "hinglish"}).is_success
    assert client.post("/api/demo/load").is_success
    assert client.get("/api/profile").json()["preferred_language"] == "hinglish"


def test_partial_setup_correction_confirmation_and_idempotency(client):
    initial = voice(client, "Please add vitamin C 500 milligrams, one tablet every morning at 9 a.m.", preferred_language="en")
    draft = initial["pending_setup"]
    assert (draft["name"], draft["strength"], draft["times"]) == ("Vitamin C", "500 mg", ["09:00"])
    assert initial["extra"]["missing_fields"] == ["food instruction"]
    assert "according to your instructions" in initial["spoken_text"]
    premature = voice(client, "Yeah, that's correct", pending_setup=draft)
    assert premature["intent"] == "setup_incomplete"

    review = voice(client, "After breakfast", pending_setup=draft, preferred_language="en")
    assert review["needs_confirmation"] and "nine in the morning" in review["spoken_text"]
    corrected = voice(client, "Not 9 AM, make it 10 AM", pending_setup=review["pending_setup"], preferred_language="en")
    assert corrected["needs_confirmation"] and "ten in the morning" in corrected["spoken_text"]
    draft = corrected["pending_setup"]
    uncertain = voice(client, "Yes, actually no", pending_setup=draft)
    assert uncertain["needs_confirmation"]
    assert not any(m["name"] == "Vitamin C" for m in client.get("/api/medicines").json())
    for response in ("हाँ, सही है।", "Yeah, that's correct"):
        assert voice(client, response, pending_setup=draft)["intent"] == "medicine_saved"
    saved = [m for m in client.get("/api/medicines").json() if m["name"] == "Vitamin C"]
    assert len(saved) == 1 and saved[0]["times"] == ["10:00"]

    hindi = voice(client, "विटामिन डी की एक गोली रोज़ सुबह १०:०० बजे लेनी है।")
    assert hindi["extra"]["missing_fields"] == ["strength", "food instruction"]
    assert hindi["pending_setup"]["name"] == "विटामिन डी"
    strength = voice(client, "६०० मिलीग्राम", pending_setup=hindi["pending_setup"])
    assert strength["extra"]["missing_fields"] == ["food instruction"]
    review = voice(client, "नाश्ते के बाद", pending_setup=strength["pending_setup"])
    assert review["needs_confirmation"]
    for rejection in ("नहीं, गलत है।", "No, that is incorrect", "Nahi, cancel karo"):
        assert voice(client, rejection, pending_setup=review["pending_setup"])["intent"] == "setup_cancelled"
    assert not any(m["name"] == "विटामिन डी" for m in client.get("/api/medicines").json())


def test_active_dose_scope_stock_once_snooze_and_escalation(client):
    assert advance(client, 1)["newly_due"]
    telma = next(d for d in doses(client) if d["medicine_name"] == "Telma")
    telma_id = telma["id"]
    stock = lambda: next(m["stock_count"] for m in client.get("/api/medicines").json() if m["name"] == "Telma")
    before = stock()
    assert voice(client, "I have taken my medicine")["intent"] == "medicine_not_found"
    for words in ("I think I took Telma", "Crocin ले ली", "Telmah le li", "Telma or Crocin le li", "Metformin le li"):
        answer = voice(client, words, active_dose_event_id=telma_id)
        assert answer["intent"] not in {"dose_taken", "dose_skip", "dose_snooze"}
    assert voice(client, "बाद में लूँगी", active_dose_event_id=telma_id)["active_dose_event"]["status"] == "snoozed"
    assert stock() == before
    assert voice(client, "मैंने अपनी दवा ले ली है", active_dose_event_id=telma_id)["active_dose_event"]["status"] == "taken"
    assert client.post(f"/api/doses/{telma_id}/action", json={"action": "taken"}).is_success
    assert voice(client, "Maine dawai le li hai", active_dose_event_id=telma_id)["intent"] == "medicine_not_found"
    assert stock() == before - 1
    for minutes in (15, 15, 15, 60):
        assert telma_id not in advance(client, minutes)["missed_dose_event_ids"]
    assert not any(x["alert_type"] == "missed_dose" and x["medicine_name"] == "Telma"
                   for x in client.get("/api/family/outbox").json())


def test_refill_view_and_weekly_draft_remain_consistent(client):
    metformin = next(m for m in client.get("/api/medicines").json() if m["name"] == "Metformin")
    refill = lambda: next(x for x in client.get("/api/family/outbox").json() if x["alert_type"] == "refill")
    original = refill()
    assert client.post(f"/api/medicines/{metformin['id']}/stock", json={"stock_count": 3}).is_success
    assert "3 tablets" in refill()["current_message"]
    assert client.post(f"/api/medicines/{metformin['id']}/stock", json={"stock_count": 13}).is_success
    resolved = refill()
    assert not resolved["actionable"]
    assert resolved["current_wa_link"] is None
    assert resolved["message"] == original["message"]
    assert "Metformin" not in client.get("/api/summary/weekly").json()["summary_text_en"]
    report = client.post("/api/summary/weekly/send-sunday")
    assert report.is_success and report.json()["alert_type"] == "weekly_summary"


def test_edge_queries_in_every_preferred_language(client):
    requests = {
        "किस दवा का स्टॉक कम है?": "query_finishing_soon",
        "मेरी कौन सी मेडिसिन का स्टॉक कम है?": "query_finishing_soon",
        "Meri kaunsi medicine ka stock kam hai?": "query_finishing_soon",
        "मेरी next medicine कब लेनी है?": "query_next_dose",
        "Meri next medicine kab leni hai?": "query_next_dose",
        "आज मुझे कौन सी दवाई लेनी है?": "query_today_due",
        "Aaj mujhe kaunsi medicine leni hai?": "query_today_due",
        "Which tablet is finishing soon?": "query_finishing_soon",
        "When is my next medicine due?": "query_next_dose",
        "आज कौन सी दवाएँ हैं?": "query_today_schedule",
        "What medicines are scheduled today?": "query_today_schedule",
        "अगली दवा कब है?": "query_next_dose",
        "Which medicines have low stock?": "query_finishing_soon",
        "Kis dawai ka stock kam hai": "query_finishing_soon",
    }
    for language in ("hi", "en", "hinglish"):
        for transcript, intent in requests.items():
            ans = voice(client, transcript, preferred_language=language)
            assert ans["intent"] == intent, transcript
            assert "Metformin" in ans["reply_text"] if intent == "query_finishing_soon" else "Telma" in ans["reply_text"]
            if language != "hinglish":
                assert ans["reply_lang"] == language


@pytest.mark.parametrize("strength", ["500 mg", "500 milligram", "500 milligrams", "500 मिलीग्राम",
                                     "five hundred milligrams", "पाँच सौ मिलीग्राम"])
def test_edge_vitamin_c_strength_formats(strength):
    answer = parse_with_rules(f"Add Vitamin C {strength}, one tablet every morning at nine thirty AM.")
    assert (answer.medicine_query, answer.strength, answer.dose, answer.times) == ("Vitamin C", "500 mg", 1, ["09:30"])
    assert answer.missing_setup_fields == ["food instruction"]


def test_edge_setup_followups_preserve_valid_fields(client):
    def known(draft):
        return {key: draft[key] for key in ("name", "strength", "dose", "times", "food_instruction")}

    start = voice(client, "Add Vitamin C 500 milligrams, one tablet every morning at 9 AM.", preferred_language="en")
    assert start["extra"]["missing_fields"] == ["food instruction"]
    early = voice(client, "सुबह दस बजे कर दीजिए।", pending_setup=start["pending_setup"])
    assert early["extra"]["missing_fields"] == ["food instruction"]
    assert early["pending_setup"]["times"] == ["10:00"]

    review = voice(client, "After breakfast.", pending_setup=start["pending_setup"], preferred_language="en")
    correction = voice(client, "Change the time to 10:00 AM.", pending_setup=review["pending_setup"], preferred_language="en")
    assert correction["needs_confirmation"]
    assert known(correction["pending_setup"]) == {
        "name": "Vitamin C", "strength": "500 mg", "dose": 1, "times": ["10:00"], "food_instruction": "after breakfast",
    }
    roman = voice(client, "Time 11 AM kar do", pending_setup=correction["pending_setup"])
    assert known(roman["pending_setup"]) == {**known(correction["pending_setup"]), "times": ["11:00"]}
    assert roman["pending_setup"]["_token"] == start["pending_setup"]["_token"]
    assert voice(client, "No, that is incorrect", pending_setup=roman["pending_setup"])["intent"] == "setup_cancelled"
    assert not any(m["name"] == "Vitamin C" for m in client.get("/api/medicines").json())

    hindi = voice(client, "विटामिन सी ५०० मिलीग्राम एक गोली रोज सुबह १० बजे नाश्ते के बाद")
    assert hindi["needs_confirmation"] and hindi["pending_setup"]["name"] == "Vitamin C"
    for _ in range(2):
        assert voice(client, "हाँ, सही है", pending_setup=hindi["pending_setup"])["intent"] == "medicine_saved"
    saved = [m for m in client.get("/api/medicines").json() if m["name"] == "Vitamin C"]
    assert len(saved) == 1 and saved[0]["strength"] == "500 mg"

    alias = parse_with_rules("विटामिन Si 500 mg एक गोली सुबह दस बजे नाश्ते के बाद")
    assert alias.medicine_query == "Vitamin C"
    unknown = voice(client, "Vitamin 500 mg one tablet every morning at nine after breakfast")
    assert unknown["extra"]["missing_fields"] == ["name"]
    name = voice(client, "Change the name to vitamin D", pending_setup=unknown["pending_setup"])
    assert name["needs_confirmation"] and name["pending_setup"]["name"] == "Vitamin D"


@pytest.mark.parametrize("transcript", [
    "अभी नहीं अभी दवाई नहीं ली, बाद में लूँगी।",
    "अभी नहीं", "बाद में लूँगी", "बाद में लूंगा", "अभी दवाई नहीं ली है",
    "नहीं, अभी दवाई नहीं ली, बाद में लूँगी", "Abhi nahi, baad mein lungi",
    "I haven't taken it yet", "Not now, later", "I will take it later",
])
def test_edge_later_is_contextual_and_does_not_consume_stock(client, transcript):
    advance(client, 1)
    telma = next(d for d in doses(client) if d["medicine_name"] == "Telma")
    stock = lambda: next(m["stock_count"] for m in client.get("/api/medicines").json() if m["name"] == "Telma")
    initial = stock()
    answer = voice(client, transcript, active_dose_event_id=telma["id"])
    assert answer["intent"] == "dose_snooze" and answer["active_dose_event"]["status"] == "snoozed"
    assert stock() == initial


def test_edge_dose_conflicts_and_medical_advice_do_not_mutate(client):
    advance(client, 1)
    telma = next(d for d in doses(client) if d["medicine_name"] == "Telma")
    before = client.get("/api/medicines").json()
    for text in ("I took it, later", "मैंने ले ली है या बाद में लूँगी", "Abhi nahi, maybe later"):
        ans = voice(client, text, active_dose_event_id=telma["id"])
        assert ans["needs_repeat"] and ans["show_noise_buttons"]
    for text in ("क्या मैं आज बीपी की दो गोलियाँ ले सकती हूँ?", "Can I take a double dose today?",
                 "Kya main aaj double dose le sakti hoon?"):
        ans = voice(client, text, active_dose_event_id=telma["id"])
        assert ans["intent"] == "medical_advice" and ans["offer_message_son"]
        assert "डॉक्टर" in ans["spoken_text"]
    assert any(d["id"] == telma["id"] and d["status"] == "due" for d in doses(client))
    assert client.get("/api/medicines").json() == before


def test_weekly_spoken_summary_uses_actual_counts(client):
    metformin = next(m for m in client.get("/api/medicines").json() if m["name"] == "Metformin")
    assert client.post(f"/api/medicines/{metformin['id']}/stock", json={"stock_count": 13}).is_success
    summary = client.get("/api/summary/weekly").json()
    assert (summary["taken_total"], summary["elapsed_count"], summary["pending_count"]) == (5, 5, 4)
    assert "चार खुराकें अभी बाकी हैं" in summary["spoken_summary_hi"]
    assert "Four doses are still scheduled" in summary["spoken_summary_en"]
    assert "रिफ़िल" in summary["spoken_summary_hinglish"]
    for lang in ("hi", "en", "hinglish"):
        assert "%" not in summary[f"spoken_summary_{lang}"]
        assert "शून्य" not in summary[f"spoken_summary_{lang}"]
        assert "zero" not in summary[f"spoken_summary_{lang}"].lower()
    draft = client.post("/api/summary/weekly/send-sunday").json()
    assert draft["message"] == summary["summary_text_en"]

    for minutes in (1, 2, 13, 15, 15, 60):
        advance(client, minutes)
    metformin_dose = next(d for d in doses(client) if d["medicine_name"] == "Metformin" and d["status"] == "due")
    assert client.post(f"/api/doses/{metformin_dose['id']}/action", json={"action": "skip"}).is_success
    mixed = client.get("/api/summary/weekly").json()
    assert (mixed["missed_count"], mixed["skipped_count"], mixed["pending_count"]) == (1, 1, 2)
    assert "एक खुराक छूट गई" in mixed["spoken_summary_hi"]
    assert "एक खुराक छोड़ी गई" in mixed["spoken_summary_hi"]
    assert "missed one dose" in mixed["spoken_summary_en"]
    assert "skipped one dose" in mixed["spoken_summary_en"]
