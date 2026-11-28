from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.app.database import Base
from backend.app.demo import load_kamla_demo_data
from backend.app.models import AuditLog, DoseEvent, FamilyOutbox, Medicine
from backend.app.routes import advance_demo_clock, delete_medicine, update_medicine, update_medicine_stock
from backend.app.schemas import DemoClockAdvanceIn, MedicineUpdate, StockUpdateIn
from backend.app.summary import compute_weekly_summary


@pytest.fixture()
def db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine, autoflush=False) as session:
        yield session


def test_demo_and_stock_updates_share_one_alert_per_medicine(db):
    now = datetime(2026, 11, 28, 7, 59)
    for _ in range(2):
        load_kamla_demo_data(db, now)
        alert = db.query(FamilyOutbox).filter_by(alert_type="refill").one()
        assert (alert.recipient_name, alert.medicine_name) == ("Rahul", "Metformin")
        assert "4.0 days" in alert.message

    med = db.query(Medicine).filter_by(name="Telma").one()
    update_medicine_stock(med.id, StockUpdateIn(stock_count=5), db)
    assert db.query(FamilyOutbox).count() == 1
    update_medicine(med.id, MedicineUpdate(stock_count=4), db)
    advance_demo_clock(DemoClockAdvanceIn(set_iso=(now + timedelta(days=1)).isoformat()), db)
    update_medicine(med.id, MedicineUpdate(name="Telma renamed", stock_count=2), db)
    update_medicine_stock(med.id, StockUpdateIn(stock_count=1), db)
    assert db.query(FamilyOutbox).filter_by(alert_type="refill").count() == 2
    assert db.query(AuditLog).filter_by(event_type="refill_alert").count() == 2


def test_reused_medicine_id_has_its_own_refill_alert(db):
    load_kamla_demo_data(db)
    last = db.query(Medicine).order_by(Medicine.id.desc()).first()
    old_id = last.id
    update_medicine_stock(old_id, StockUpdateIn(stock_count=2), db)
    delete_medicine(old_id, db)
    new = Medicine(name="New prescription", stock_count=2)
    db.add(new)
    db.commit()
    assert new.id == old_id
    update_medicine_stock(new.id, StockUpdateIn(stock_count=2), db)
    assert db.query(FamilyOutbox).filter_by(refill_medicine_id=new.id).one().medicine_name == new.name


def test_only_elapsed_doses_count_and_late_doses_are_not_on_time(db):
    now = datetime(2026, 11, 28, 7, 59)
    load_kamla_demo_data(db, now)
    summary = compute_weekly_summary(db, now)
    assert (summary.elapsed_count, summary.pending_count, summary.adherence_percent) == (5, 4, 100)
    previous = db.query(DoseEvent).filter_by(status="taken").first()
    previous.confirmed_at = previous.scheduled_at + timedelta(minutes=46)
    db.commit()
    summary = compute_weekly_summary(db, now)
    assert (summary.taken_on_time, summary.taken_total, summary.missed_count) == (4, 5, 0)
    assert summary.adherence_percent == 80


def test_disabling_demo_clock_restores_india_time(db, monkeypatch):
    now = datetime(2026, 11, 28, 12, 22)
    monkeypatch.setattr("backend.app.scheduler.india_now_naive", lambda: now)
    load_kamla_demo_data(db, now)
    result = advance_demo_clock(DemoClockAdvanceIn(enable=False, minutes=0), db)
    assert result["demo_clock_enabled"] is False
    assert result["demo_time_iso"] == now.isoformat()
