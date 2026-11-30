"""Plain-code medicine scheduler, 15-min x3 reminder repeats, and 60-min escalation."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from sqlalchemy.orm import Session

from .alerts import create_missed_dose_alert, create_refill_alert
from .inventory import decrement_stock_for_taken_dose, parse_times
from .models import AuditLog, DoseEvent, Medicine, UserProfile
from .timeutils import india_now_naive

REMINDER_REPEAT_MINUTES = 15
MAX_REMINDER_ATTEMPTS = 3
FAMILY_ALERT_AFTER_MINUTES = 60
NO_ANSWER_LOUDER_MINUTES = 2


def get_effective_now(db: Session, override_now: datetime | None = None) -> datetime:
    """Return current time or simulated Demo Clock time."""
    if override_now is not None:
        return override_now.replace(tzinfo=None)
    profile = db.query(UserProfile).first()
    if profile and profile.demo_clock_enabled and profile.demo_time_iso:
        try:
            return datetime.fromisoformat(profile.demo_time_iso).replace(tzinfo=None)
        except ValueError:
            pass
    return india_now_naive()


def ensure_daily_schedule(
    db: Session,
    target_date: date | None = None,
    now: datetime | None = None,
    *,
    commit: bool = True,
) -> list[DoseEvent]:
    """Generate today's DoseEvent rows deterministically for all active medicines."""
    ref_now = now or get_effective_now(db)
    day = target_date or ref_now.date()
    day_str = day.isoformat()

    existing = (
        db.query(DoseEvent)
        .filter(DoseEvent.dose_date == day_str)
        .all()
    )
    existing_keys = {(e.medicine_id, e.scheduled_time) for e in existing}

    active_meds = db.query(Medicine).filter(Medicine.active.is_(True)).all()
    created: list[DoseEvent] = []
    for med in active_meds:
        for time_str in parse_times(med.times_json):
            if (med.id, time_str) in existing_keys:
                continue
            try:
                hh, mm = [int(x) for x in time_str.split(":")[:2]]
            except ValueError:
                hh, mm = 8, 0
            scheduled_dt = datetime(day.year, day.month, day.day, hh, mm, 0)
            initial_status = "due" if ref_now >= scheduled_dt else "pending"
            event = DoseEvent(
                medicine_id=med.id,
                medicine_name=med.name,
                dose_date=day_str,
                scheduled_time=f"{hh:02d}:{mm:02d}",
                scheduled_at=scheduled_dt,
                status=initial_status,
                reminder_attempt=0,
                last_reminded_at=scheduled_dt if initial_status == "due" else None,
                next_reminder_at=(
                    scheduled_dt + timedelta(minutes=REMINDER_REPEAT_MINUTES)
                    if initial_status == "due"
                    else None
                ),
                created_at=ref_now,
            )
            db.add(event)
            created.append(event)

    if created:
        if commit:
            db.commit()
        else:
            db.flush()
    return (
        db.query(DoseEvent)
        .filter(DoseEvent.dose_date == day_str)
        .order_by(DoseEvent.scheduled_at.asc(), DoseEvent.id.asc())
        .all()
    )


def evaluate_reminders(db: Session, now: datetime | None = None) -> dict:
    """
    Advance deterministic reminder state machine for all unconfirmed doses up to `now`.

    Rules (plain code):
    1. At scheduled_at -> status becomes `due` (attempt 0).
    2. If no answer after 2 minutes -> repeat once louder (`louder_repeated=True`).
    3. Every 15 minutes (for Snooze or No Answer), re-trigger reminder up to 3 times (`attempt` 1, 2, 3).
    4. 60 minutes after the 3rd reminder (`attempt == 3`), if still unconfirmed -> mark `missed` and send FamilyOutbox alert.
    """
    ref_now = now or get_effective_now(db)
    ensure_daily_schedule(db, target_date=ref_now.date(), now=ref_now)

    active_events = (
        db.query(DoseEvent)
        .filter(DoseEvent.status.in_(["pending", "due", "snoozed"]))
        .order_by(DoseEvent.scheduled_at.asc())
        .all()
    )

    newly_due: list[DoseEvent] = []
    louder_repeats: list[DoseEvent] = []
    repeat_reminders: list[DoseEvent] = []
    family_alerts = []
    missed_events: list[DoseEvent] = []

    profile = db.query(UserProfile).first()
    parent_label = "Papa"
    if profile and profile.name and profile.name.lower() == "kamla":
        parent_label = "Papa/Maa"

    for event in active_events:
        # Step A: Initial scheduled time reached
        if event.status == "pending" and ref_now >= event.scheduled_at:
            event.status = "due"
            event.reminder_attempt = 0
            event.last_reminded_at = event.scheduled_at
            event.next_reminder_at = event.scheduled_at + timedelta(minutes=REMINDER_REPEAT_MINUTES)
            db.add(
                AuditLog(
                    event_type="reminder_sent",
                    medicine_name=event.medicine_name,
                    status="due",
                    reply_text=f"Reminder 0 at {event.scheduled_time}",
                    created_at=event.scheduled_at,
                )
            )
            newly_due.append(event)

        if event.status not in ("due", "snoozed"):
            continue

        # Step B: No answer to initial reminder -> repeat once louder
        if (
            event.status == "due"
            and not event.louder_repeated
            and event.last_reminded_at is not None
            and ref_now >= event.last_reminded_at + timedelta(minutes=NO_ANSWER_LOUDER_MINUTES)
        ):
            event.louder_repeated = True
            db.add(
                AuditLog(
                    event_type="louder_repeat",
                    medicine_name=event.medicine_name,
                    status="due",
                    reply_text="No answer — repeated once louder",
                    created_at=ref_now,
                )
            )
            louder_repeats.append(event)

        # Step C: Catch up deterministic 15-min repeats (up to 3) and 60-min post-3rd-reminder family alert
        while (
            event.reminder_attempt < MAX_REMINDER_ATTEMPTS
            and event.next_reminder_at is not None
            and ref_now >= event.next_reminder_at
        ):
            trigger_time = event.next_reminder_at
            event.reminder_attempt += 1
            event.status = "due"
            event.last_reminded_at = trigger_time
            if event.reminder_attempt < MAX_REMINDER_ATTEMPTS:
                event.next_reminder_at = trigger_time + timedelta(minutes=REMINDER_REPEAT_MINUTES)
            else:
                # 3rd reminder sent; family alert fires 60 minutes later if unconfirmed
                event.next_reminder_at = trigger_time + timedelta(minutes=FAMILY_ALERT_AFTER_MINUTES)
            db.add(
                AuditLog(
                    event_type="reminder_sent",
                    medicine_name=event.medicine_name,
                    status="due",
                    reply_text=f"Repeat reminder {event.reminder_attempt} of {MAX_REMINDER_ATTEMPTS}",
                    created_at=trigger_time,
                )
            )
            repeat_reminders.append(event)

        if (
            event.status == "snoozed" and event.reminder_attempt == MAX_REMINDER_ATTEMPTS
            and event.last_reminded_at and event.next_reminder_at
            and event.next_reminder_at - event.last_reminded_at == timedelta(minutes=REMINDER_REPEAT_MINUTES)
            and ref_now >= event.next_reminder_at
        ):
            event.status = "due"
            event.last_reminded_at = event.next_reminder_at
            event.next_reminder_at += timedelta(minutes=FAMILY_ALERT_AFTER_MINUTES)
            db.add(AuditLog(event_type="reminder_sent", medicine_name=event.medicine_name, status="due",
                            reply_text="Final reminder after snooze", created_at=event.last_reminded_at))
            repeat_reminders.append(event)

        # Step D: 60 minutes after the last reminder -> create a family draft
        if (
            event.reminder_attempt >= MAX_REMINDER_ATTEMPTS
            and not event.alert_sent
            and event.next_reminder_at is not None
            and ref_now >= event.next_reminder_at
        ):
            alert_time = event.next_reminder_at
            db.flush()
            claimed = db.query(DoseEvent).filter(
                DoseEvent.id == event.id, DoseEvent.alert_sent.is_(False),
                DoseEvent.status.in_(["due", "snoozed"]), DoseEvent.next_reminder_at <= ref_now,
            ).update({"status": "missed", "alert_sent": True}, synchronize_session=False)
            db.refresh(event)
            if not claimed:
                continue
            db.add(
                AuditLog(
                    event_type="dose_missed",
                    medicine_name=event.medicine_name,
                    status="missed",
                    words_heard=event.words_heard,
                    reply_text="No confirmation 60 minutes after 3rd reminder",
                    created_at=alert_time,
                )
            )
            outbox_item = create_missed_dose_alert(
                db, event, parent_label=parent_label, now=alert_time
            )
            family_alerts.append(outbox_item)
            missed_events.append(event)

    db.commit()
    return {
        "newly_due": newly_due,
        "louder_repeats": louder_repeats,
        "repeat_reminders": repeat_reminders,
        "family_alerts": family_alerts,
        "missed_events": missed_events,
    }


def mark_dose_taken(
    db: Session,
    event: DoseEvent,
    now: datetime | None = None,
    words_heard: str = "",
    confidence: float | None = None,
) -> tuple[DoseEvent, float, bool]:
    """Mark a dose taken, decrement stock, and trigger refill alert if < 5 days."""
    ref_now = now or get_effective_now(db)
    values = {"status": "taken", "confirmed_at": ref_now, "next_reminder_at": None}
    if words_heard:
        values["words_heard"] = words_heard
    if confidence is not None:
        values["confidence"] = confidence
    # Claim exactly once even if a tap and a recognition callback arrive together.
    claimed = db.query(DoseEvent).filter(
        DoseEvent.id == event.id, DoseEvent.status.in_(["pending", "due", "snoozed"]),
    ).update(values, synchronize_session=False)
    db.refresh(event)
    if not claimed:
        db.rollback()
        return event, 0.0, False

    days_left = 0.0
    low_stock = False
    if event.medicine:
        db.refresh(event.medicine)
        days_left, low_stock = decrement_stock_for_taken_dose(event.medicine)
        if low_stock:
            create_refill_alert(db, event.medicine, days_left, now=ref_now)

    db.add(
        AuditLog(
            event_type="dose_taken",
            medicine_name=event.medicine_name,
            status="taken",
            words_heard=words_heard or event.words_heard,
            reply_text="Well done, noted.",
            created_at=ref_now,
        )
    )
    db.commit()
    db.refresh(event)
    return event, days_left, low_stock


def snooze_dose(
    db: Session,
    event: DoseEvent,
    now: datetime | None = None,
    words_heard: str = "",
    confidence: float | None = None,
) -> tuple[DoseEvent, bool]:
    """
    Snooze a dose ('Baad mein'): remind again after 15 minutes, up to 3 times.
    Returns (updated_event, max_snoozes_reached).
    """
    ref_now = now or get_effective_now(db)
    if words_heard:
        event.words_heard = words_heard
    if confidence is not None:
        event.confidence = confidence

    max_reached = False
    if event.reminder_attempt < MAX_REMINDER_ATTEMPTS:
        event.reminder_attempt += 1
        event.status = "snoozed"
        event.last_reminded_at = ref_now
        event.next_reminder_at = ref_now + timedelta(minutes=REMINDER_REPEAT_MINUTES)
    else:
        max_reached = True
        event.status = "snoozed"
        event.last_reminded_at = ref_now
        event.next_reminder_at = ref_now + timedelta(minutes=FAMILY_ALERT_AFTER_MINUTES)

    db.add(
        AuditLog(
            event_type="dose_snoozed",
            medicine_name=event.medicine_name,
            status="snoozed",
            words_heard=words_heard or event.words_heard,
            reply_text=(
                f"Snoozed 15 min (attempt {event.reminder_attempt}/{MAX_REMINDER_ATTEMPTS})"
                if not max_reached
                else "Final reminder snoozed; family alert in 60 min if unconfirmed"
            ),
            created_at=ref_now,
        )
    )
    db.commit()
    db.refresh(event)
    return event, max_reached


def skip_dose(
    db: Session,
    event: DoseEvent,
    now: datetime | None = None,
    words_heard: str = "",
    confidence: float | None = None,
) -> DoseEvent:
    """Record a dose as skipped ('Nahi leni') without giving medical advice."""
    ref_now = now or get_effective_now(db)
    event.status = "skipped"
    event.confirmed_at = ref_now
    event.next_reminder_at = None
    if words_heard:
        event.words_heard = words_heard
    if confidence is not None:
        event.confidence = confidence

    db.add(
        AuditLog(
            event_type="dose_skipped",
            medicine_name=event.medicine_name,
            status="skipped",
            words_heard=words_heard or event.words_heard,
            reply_text="Recorded as skipped. Asked if there is any problem.",
            created_at=ref_now,
        )
    )
    db.commit()
    db.refresh(event)
    return event
