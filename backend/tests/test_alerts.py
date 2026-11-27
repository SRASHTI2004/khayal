"""Tests for family alert rules, wa.me links, refill <5 days alert, and weekly summary."""

from __future__ import annotations

from datetime import datetime, timedelta
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.alerts import (
    build_wa_link,
    create_medical_escalation_alert,
    create_refill_alert,
    create_weekly_summary_alert,
)
from backend.app.database import Base
from backend.app.inventory import calculate_days_left, is_low_stock
from backend.app.models import DoseEvent, FamilyContact, FamilyOutbox, Medicine, UserProfile
from backend.app.scheduler import mark_dose_taken
from backend.app.summary import compute_weekly_summary


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    db.add(UserProfile(name="Kamla", age=72, preferred_language="hi"))
    db.add(FamilyContact(name="Rahul", relation="Son", phone="+91 98765 43210", is_primary=True))
    db.commit()
    try:
        yield db
    finally:
        db.close()


def test_wa_me_link_builder():
    link = build_wa_link("+91 98765-43210", "Papa did not confirm Telma 40 today, please call once.")
    assert link.startswith("https://wa.me/919876543210?text=")
    assert "Telma" in link


def test_refill_alert_triggers_below_5_days_and_deduplicates_today(db_session):
    med = Medicine(
        name="Metformin",
        strength="500",
        dose=1,
        dose_unit="tablet",
        times_json='["08:30", "20:30"]',
        food_instruction="after meals",
        stock_count=9,  # 9 / 2 per day = 4.5 days (< 5 days)
        active=True,
    )
    db_session.add(med)
    db_session.commit()

    days = calculate_days_left(med.stock_count, med.dose, ["08:30", "20:30"])
    assert days == 4.5
    assert is_low_stock(days) is True

    now = datetime(2026, 11, 27, 9, 0, 0)
    a1 = create_refill_alert(db_session, med, days, now=now)
    a2 = create_refill_alert(db_session, med, days, now=now + timedelta(hours=2))
    assert a1.id == a2.id
    assert db_session.query(FamilyOutbox).filter(FamilyOutbox.alert_type == "refill").count() == 1


def test_taking_dose_triggers_refill_when_stock_drops_below_5_days(db_session):
    med = Medicine(
        name="Thyronorm",
        strength="50",
        dose=1,
        dose_unit="tablet",
        times_json='["07:00"]',
        food_instruction="before breakfast",
        stock_count=5,  # 5 days -> taking 1 makes it 4 (< 5 days)
        active=True,
    )
    db_session.add(med)
    db_session.flush()
    ev = DoseEvent(
        medicine_id=med.id,
        medicine_name=med.name,
        dose_date="2026-11-27",
        scheduled_time="07:00",
        scheduled_at=datetime(2026, 11, 27, 7, 0, 0),
        status="due",
    )
    db_session.add(ev)
    db_session.commit()

    _, days_left, low_stock = mark_dose_taken(db_session, ev, now=datetime(2026, 11, 27, 7, 5, 0))
    assert days_left == 4.0
    assert low_stock is True
    alerts = db_session.query(FamilyOutbox).filter(FamilyOutbox.alert_type == "refill").all()
    assert len(alerts) == 1
    assert "Thyronorm" in alerts[0].message


def test_medical_escalation_and_weekly_summary_alert(db_session):
    med = Medicine(
        name="Ecosprin",
        strength="75",
        dose=1,
        dose_unit="tablet",
        times_json='["21:30"]',
        food_instruction="after dinner",
        stock_count=3,
        active=True,
    )
    db_session.add(med)
    db_session.flush()
    now = datetime(2026, 11, 29, 10, 0, 0)  # Sunday
    db_session.add(
        DoseEvent(
            medicine_id=med.id,
            medicine_name=med.name,
            dose_date="2026-11-29",
            scheduled_time="09:00",
            scheduled_at=datetime(2026, 11, 29, 9, 0, 0),
            status="taken",
            confirmed_at=datetime(2026, 11, 29, 9, 10, 0),
        )
    )
    db_session.commit()

    esc = create_medical_escalation_alert(db_session, "Should I stop this tablet?", now=now)
    assert "did not give medical advice" in esc.message

    summary = compute_weekly_summary(db_session, now)
    assert summary.taken_on_time == 1
    assert len(summary.refill_medicines) == 1

    weekly_alert = create_weekly_summary_alert(db_session, summary.summary_text_en, now=now)
    assert weekly_alert.alert_type == "weekly_summary"
    assert "Ecosprin" in weekly_alert.message
