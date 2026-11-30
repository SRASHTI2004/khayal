"""Demo data seeder (Kamla, aged 72, 4 medicines + son contact) and Demo Clock controls."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from .alerts import check_refill
from .models import (
    AuditLog,
    DoseEvent,
    FamilyContact,
    FamilyOutbox,
    Medicine,
    UserProfile,
)
from .scheduler import ensure_daily_schedule
from .timeutils import india_now_naive


def load_kamla_demo_data(db: Session, now: datetime | None = None) -> dict:
    """
    Reset database to clean demo state for Kamla (72) with 4 medicines and her son Rahul.
    Also seeds yesterday's night dose so 'Was last night's tablet taken?' works immediately.
    """
    ref_now = now or india_now_naive()
    today = ref_now.date()
    yesterday = today - timedelta(days=1)

    # Clear existing records
    db.query(DoseEvent).delete()
    db.query(Medicine).delete()
    db.query(FamilyContact).delete()
    db.query(FamilyOutbox).delete()
    db.query(AuditLog).delete()
    previous = db.query(UserProfile).first()
    language = previous.preferred_language if previous else "hi"
    db.query(UserProfile).delete()
    db.flush()

    profile = UserProfile(
        name="Kamla",
        age=72,
        preferred_language=language,
        demo_clock_enabled=True,
        demo_time_iso=datetime(today.year, today.month, today.day, 7, 59, 0).isoformat(),
    )
    db.add(profile)

    son = FamilyContact(
        name="Rahul",
        relation="Son",
        phone="+91 9876543210",
        is_primary=True,
    )
    db.add(son)

    demo_meds = [
        Medicine(
            name="Telma",
            strength="40",
            dose=1,
            dose_unit="tablet",
            times_json=json.dumps(["08:00"]),
            food_instruction="after breakfast",
            stock_count=12,
            aliases="bp, blood pressure, telma",
            active=True,
        ),
        Medicine(
            name="Metformin",
            strength="500",
            dose=1,
            dose_unit="tablet",
            times_json=json.dumps(["08:30", "20:30"]),
            food_instruction="after meals",
            stock_count=8,  # 8 / 2 per day = 4 days (< 5 days -> refill test ready)
            aliases="sugar, diabetes, metformin",
            active=True,
        ),
        Medicine(
            name="Thyronorm",
            strength="50",
            dose=1,
            dose_unit="tablet",
            times_json=json.dumps(["07:00"]),
            food_instruction="before breakfast",
            stock_count=20,
            aliases="thyroid, thyronorm, khali pet",
            active=True,
        ),
        Medicine(
            name="Ecosprin",
            strength="75",
            dose=1,
            dose_unit="tablet",
            times_json=json.dumps(["21:30"]),
            food_instruction="after dinner",
            stock_count=18,
            aliases="heart, blood thinner, ecosprin",
            active=True,
        ),
    ]
    for m in demo_meds:
        db.add(m)
    db.flush()

    for medicine in demo_meds:
        check_refill(db, medicine, datetime.fromisoformat(profile.demo_time_iso))

    # Seed yesterday's history for weekly summary & "last night's tablet" question
    thyro = demo_meds[2]
    telma = demo_meds[0]
    met = demo_meds[1]
    eco = demo_meds[3]

    yesterday_events = [
        DoseEvent(
            medicine_id=thyro.id,
            medicine_name=thyro.name,
            dose_date=yesterday.isoformat(),
            scheduled_time="07:00",
            scheduled_at=datetime(yesterday.year, yesterday.month, yesterday.day, 7, 0),
            status="taken",
            words_heard="le li",
            confirmed_at=datetime(yesterday.year, yesterday.month, yesterday.day, 7, 10),
        ),
        DoseEvent(
            medicine_id=telma.id,
            medicine_name=telma.name,
            dose_date=yesterday.isoformat(),
            scheduled_time="08:00",
            scheduled_at=datetime(yesterday.year, yesterday.month, yesterday.day, 8, 0),
            status="taken",
            words_heard="BP wali tablet le li",
            confirmed_at=datetime(yesterday.year, yesterday.month, yesterday.day, 8, 12),
        ),
        DoseEvent(
            medicine_id=met.id,
            medicine_name=met.name,
            dose_date=yesterday.isoformat(),
            scheduled_time="20:30",
            scheduled_at=datetime(yesterday.year, yesterday.month, yesterday.day, 20, 30),
            status="taken",
            words_heard="haan le li",
            confirmed_at=datetime(yesterday.year, yesterday.month, yesterday.day, 20, 40),
        ),
        DoseEvent(
            medicine_id=eco.id,
            medicine_name=eco.name,
            dose_date=yesterday.isoformat(),
            scheduled_time="21:30",
            scheduled_at=datetime(yesterday.year, yesterday.month, yesterday.day, 21, 30),
            status="taken",
            words_heard="raat ki goli le li",
            confirmed_at=datetime(yesterday.year, yesterday.month, yesterday.day, 21, 35),
        ),
    ]
    for ev in yesterday_events:
        db.add(ev)

    db.add(
        AuditLog(
            event_type="dose_taken",
            medicine_name="Ecosprin",
            status="taken",
            words_heard="raat ki goli le li",
            reply_text="Well done, noted.",
            created_at=datetime(yesterday.year, yesterday.month, yesterday.day, 21, 35),
        )
    )
    db.flush()

    demo_now = datetime(today.year, today.month, today.day, 7, 59, 0)
    today_events = ensure_daily_schedule(db, target_date=today, now=demo_now, commit=False)

    # Mark 07:00 Thyronorm as taken so 08:00 Telma is ready for the demo clock trigger
    for ev in today_events:
        if ev.medicine_name == "Thyronorm" and ev.scheduled_time == "07:00":
            ev.status = "taken"
            ev.words_heard = "subah khali pet le li"
            ev.confirmed_at = datetime(today.year, today.month, today.day, 7, 8, 0)
    db.commit()

    return {
        "profile": profile.name,
        "age": profile.age,
        "medicines_count": len(demo_meds),
        "demo_time_iso": profile.demo_time_iso,
    }
