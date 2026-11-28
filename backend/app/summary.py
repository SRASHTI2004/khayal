"""Plain-code weekly summary counts and voice Q&A query helpers."""

from __future__ import annotations

from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from .inventory import medicine_stock_status, parse_times
from .models import DoseEvent, Medicine
from .schemas import MedicineOut, SummaryDay, WeeklySummaryOut


def to_medicine_out(med: Medicine) -> MedicineOut:
    times = parse_times(med.times_json)
    days_left, low_stock = medicine_stock_status(med)
    return MedicineOut(
        id=med.id,
        name=med.name,
        strength=med.strength,
        dose=med.dose,
        dose_unit=med.dose_unit,
        times=times,
        food_instruction=med.food_instruction,
        stock_count=med.stock_count,
        days_left=days_left,
        low_stock=low_stock,
        photo=med.photo,
        aliases=med.aliases,
        active=med.active,
        created_at=med.created_at,
    )


def compute_weekly_summary(db: Session, now: datetime) -> WeeklySummaryOut:
    """Compute 7-day deterministic counts of taken on time, missed, skipped, and refills."""
    end_date = now.date()
    start_date = end_date - timedelta(days=6)
    start_str = start_date.isoformat()
    end_str = end_date.isoformat()

    events = (
        db.query(DoseEvent)
        .filter(DoseEvent.dose_date >= start_str, DoseEvent.dose_date <= end_str)
        .all()
    )

    total_scheduled = len(events)
    elapsed = [e for e in events if e.scheduled_at <= now and e.status != "pending"]
    elapsed_count = len(elapsed)
    taken_total = sum(1 for e in events if e.status == "taken")
    on_time = [
        e for e in elapsed
        if e.status == "taken"
        and (
            e.confirmed_at is None
            or (e.confirmed_at - e.scheduled_at) <= timedelta(minutes=45)
        )
    ]
    taken_on_time = len(on_time)
    days = []
    for offset in range(7):
        day = (start_date + timedelta(days=offset)).isoformat()
        days.append(SummaryDay(date=day, elapsed=sum(e.dose_date == day for e in elapsed),
                               on_time=sum(e.dose_date == day for e in on_time)))
    missed_count = sum(1 for e in events if e.status == "missed")
    skipped_count = sum(1 for e in events if e.status == "skipped")
    pending_count = sum(1 for e in events if e.status == "pending")

    adherence = round((taken_on_time / elapsed_count) * 100) if elapsed_count else 100

    meds = db.query(Medicine).filter(Medicine.active.is_(True)).all()
    refill_meds = [m_out for m in meds if (m_out := to_medicine_out(m)).low_stock]

    refill_names = ", ".join(f"{m.name} ({m.stock_count} left)" for m in refill_meds) or "None"
    adherence_text = (
        f"{taken_on_time} of {elapsed_count} doses taken on time ({adherence}% adherence)"
        if elapsed_count else "No elapsed doses yet"
    )
    summary_en = (
        f"Weekly Khayal Summary ({start_str} to {end_str}): "
        f"{adherence_text}, "
        f"{missed_count} missed, {skipped_count} skipped, {pending_count} pending. Refill needed: {refill_names}."
    )
    refill_names_hi = ", ".join(m.name for m in refill_meds) or "koi nahi"
    summary_hi = (
        f"Is hafte {elapsed_count} mein se {taken_on_time} dawaiyan samay par li gayin, "
        f"{missed_count} chhoot gayin, {pending_count} baaki hain. Refill ke liye: {refill_names_hi}."
    )

    return WeeklySummaryOut(
        days=days,
        start_date=start_str,
        end_date=end_str,
        total_scheduled=total_scheduled,
        elapsed_count=elapsed_count,
        taken_on_time=taken_on_time,
        taken_total=taken_total,
        missed_count=missed_count,
        skipped_count=skipped_count,
        pending_count=pending_count,
        adherence_percent=adherence,
        refill_medicines=refill_meds,
        summary_text_hi=summary_hi,
        summary_text_en=summary_en,
    )


def answer_today_due(db: Session, now: datetime, lang: str = "hi") -> str:
    """Answer 'What medicines are due today?' in 1-2 short sentences."""
    today_str = now.date().isoformat()
    due_events = (
        db.query(DoseEvent)
        .filter(
            DoseEvent.dose_date == today_str,
            DoseEvent.status.in_(["pending", "due", "snoozed"]),
        )
        .order_by(DoseEvent.scheduled_at.asc())
        .all()
    )
    if not due_events:
        return (
            "All of today's medicines are already completed."
            if lang == "en"
            else "Aaj ki sabhi dawaiyan ho chuki hain, koi baaki nahi hai."
        )

    parts = [f"{e.medicine_name} ({e.scheduled_time})" for e in due_events[:4]]
    joined = ", ".join(parts)
    if lang == "en":
        return f"You have {len(due_events)} medicine(s) due today: {joined}."
    return f"Aaj {len(due_events)} dawaiyan baaki hain: {joined}."


def answer_finishing_soon(db: Session, lang: str = "hi") -> str:
    """Answer 'Which tablet is finishing soon?' in 1-2 short sentences."""
    meds = db.query(Medicine).filter(Medicine.active.is_(True)).all()
    med_outs = sorted((to_medicine_out(m) for m in meds), key=lambda m: m.days_left)
    low = [m for m in med_outs if m.low_stock]
    if low:
        top = low[0]
        if lang == "en":
            return f"{top.name} is finishing soon with {top.stock_count} tablets left (~{top.days_left} days)."
        return f"{top.name} khatam hone wali hai, sirf {top.stock_count} goli bachi hain (lagbhag {top.days_left} din)."
    if med_outs:
        top = med_outs[0]
        if lang == "en":
            return f"All tablets are stocked for at least 5 days. {top.name} has {top.stock_count} tablets left."
        return f"Abhi sabhi dawaiyan 5 din se zyada ki hain. {top.name} mein {top.stock_count} goli bachi hain."
    return (
        "No medicines are saved yet."
        if lang == "en"
        else "Abhi koi dawai save nahi hai."
    )


def answer_last_night_taken(db: Session, now: datetime, lang: str = "hi") -> str:
    """Answer 'Was last night's tablet taken?' in 1-2 short sentences."""
    yesterday_str = (now.date() - timedelta(days=1)).isoformat()
    night_events = (
        db.query(DoseEvent)
        .filter(
            DoseEvent.dose_date == yesterday_str,
            DoseEvent.scheduled_time >= "18:00",
        )
        .order_by(DoseEvent.scheduled_at.asc())
        .all()
    )
    if not night_events:
        return (
            "There is no record for last night's tablet."
            if lang == "en"
            else "Kal raat ki kisi goli ka record nahi mila."
        )
    taken = [e.medicine_name for e in night_events if e.status == "taken"]
    not_taken = [e.medicine_name for e in night_events if e.status != "taken"]
    if not not_taken:
        names = ", ".join(taken)
        return (
            f"Yes, last night's {names} was taken."
            if lang == "en"
            else f"Haan, kal raat ki {names} le li gayi thi."
        )
    if taken:
        return (
            f"Last night {', '.join(taken)} was taken, but {', '.join(not_taken)} was not confirmed."
            if lang == "en"
            else f"Kal raat {', '.join(taken)} li thi, lekin {', '.join(not_taken)} confirm nahi hui thi."
        )
    return (
        f"No, last night's {', '.join(not_taken)} was not taken."
        if lang == "en"
        else f"Nahi, kal raat ki {', '.join(not_taken)} nahi li gayi thi."
    )
