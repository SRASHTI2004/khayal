"""Tests for deterministic daily schedule, 15-min x3 repeats, louder repeat, and 60-min family alert."""

from __future__ import annotations

from datetime import datetime, timedelta
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.database import Base
from backend.app import main as app_main
from backend.app.models import DoseEvent, FamilyContact, FamilyOutbox, Medicine, UserProfile
from backend.app.scheduler import (
    ensure_daily_schedule,
    evaluate_reminders,
    mark_dose_taken,
    skip_dose,
    snooze_dose,
)


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    db.add(UserProfile(name="Papa", age=72, preferred_language="hi"))
    db.add(FamilyContact(name="Rahul", relation="Son", phone="919876543210", is_primary=True))
    med = Medicine(
        name="Telma",
        strength="40",
        dose=1,
        dose_unit="tablet",
        times_json='["08:00"]',
        food_instruction="after breakfast",
        stock_count=10,
        active=True,
    )
    db.add(med)
    db.commit()
    try:
        yield db
    finally:
        db.close()


def test_daily_schedule_and_louder_repeat_then_3_repeats_and_family_alert(db_session):
    t0 = datetime(2026, 11, 27, 7, 50, 0)
    events = ensure_daily_schedule(db_session, target_date=t0.date(), now=t0)
    assert len(events) == 1
    assert events[0].status == "pending"

    # At 08:00 -> becomes due
    res_due = evaluate_reminders(db_session, datetime(2026, 11, 27, 8, 0, 0))
    assert len(res_due["newly_due"]) == 1
    assert events[0].status == "due"

    # At 08:02 -> no answer -> repeats once louder
    res_louder = evaluate_reminders(db_session, datetime(2026, 11, 27, 8, 2, 0))
    assert len(res_louder["louder_repeats"]) == 1
    assert events[0].louder_repeated is True

    # 15-min repeats up to 3 times (08:15, 08:30, 08:45)
    res_r1 = evaluate_reminders(db_session, datetime(2026, 11, 27, 8, 15, 0))
    assert len(res_r1["repeat_reminders"]) == 1
    assert events[0].reminder_attempt == 1

    res_r2 = evaluate_reminders(db_session, datetime(2026, 11, 27, 8, 30, 0))
    assert len(res_r2["repeat_reminders"]) == 1
    assert events[0].reminder_attempt == 2

    res_r3 = evaluate_reminders(db_session, datetime(2026, 11, 27, 8, 45, 0))
    assert len(res_r3["repeat_reminders"]) == 1
    assert events[0].reminder_attempt == 3
    assert events[0].alert_sent is False

    # 59 minutes after 3rd reminder -> still no family alert
    res_before_60 = evaluate_reminders(db_session, datetime(2026, 11, 27, 9, 44, 0))
    assert len(res_before_60["family_alerts"]) == 0
    assert events[0].alert_sent is False

    # 60 minutes after 3rd reminder (09:45) -> family alert created
    res_alert = evaluate_reminders(db_session, datetime(2026, 11, 27, 9, 45, 0))
    assert len(res_alert["family_alerts"]) == 1
    assert events[0].status == "missed"
    assert events[0].alert_sent is True
    outbox = db_session.query(FamilyOutbox).all()
    assert len(outbox) == 1
    assert "did not confirm Telma 40 today, please call once." in outbox[0].message


def test_snooze_baad_mein_3_times_and_taken_decrements_stock(db_session):
    t0 = datetime(2026, 11, 27, 8, 0, 0)
    events = ensure_daily_schedule(db_session, target_date=t0.date(), now=t0)
    ev = events[0]

    for i in range(1, 4):
        ev, max_reached = snooze_dose(db_session, ev, now=t0 + timedelta(minutes=i), words_heard="baad mein")
        assert ev.reminder_attempt == i
        assert ev.status == "snoozed"
        assert max_reached is False

    ev, days_left, low_stock = mark_dose_taken(db_session, ev, now=t0 + timedelta(minutes=10), words_heard="le li")
    assert ev.status == "taken"
    assert ev.medicine.stock_count == 9
    assert days_left == 9.0
    assert low_stock is False


def test_skip_nahi_leni_records_skipped(db_session):
    t0 = datetime(2026, 11, 27, 8, 0, 0)
    events = ensure_daily_schedule(db_session, target_date=t0.date(), now=t0)
    ev = skip_dose(db_session, events[0], now=t0, words_heard="nahi leni")
    assert ev.status == "skipped"
    assert ev.words_heard == "nahi leni"


def test_background_scheduler_tick_advances_due_events(db_session, monkeypatch):
    now = datetime(2026, 11, 27, 8, 0, 0)
    ensure_daily_schedule(db_session, target_date=now.date(), now=now - timedelta(minutes=10))
    monkeypatch.setattr(app_main, "get_engine", lambda: db_session.get_bind())

    app_main.run_scheduler_tick(now)

    db_session.expire_all()
    event = db_session.query(DoseEvent).one()
    assert event.status == "due"
