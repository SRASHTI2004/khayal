"""Plain-code family outbox alerts and WhatsApp wa.me link builder."""

from __future__ import annotations

import re
from datetime import datetime
from urllib.parse import quote
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from .inventory import medicine_stock_status

from .models import AuditLog, DoseEvent, FamilyContact, FamilyOutbox, Medicine, UserProfile
from .timeutils import india_now_naive


def build_wa_link(phone: str, message: str) -> str:
    """Build a wa.me deep link without sending any real WhatsApp message."""
    digits = re.sub(r"\D", "", phone or "")
    encoded = quote(message)
    if digits:
        return f"https://wa.me/{digits}?text={encoded}"
    return f"https://wa.me/?text={encoded}"


def get_primary_contact(db: Session) -> tuple[str, str]:
    """Return (name, phone) for the primary family contact, or sensible fallback."""
    contact = (
        db.query(FamilyContact)
        .order_by(FamilyContact.is_primary.desc(), FamilyContact.id.asc())
        .first()
    )
    if contact:
        return contact.name, contact.phone
    return "Family", ""


def _parent_label(db: Session) -> str:
    profile = db.query(UserProfile).first()
    if profile and profile.name:
        return profile.name
    return "Papa"


def create_outbox_message(
    db: Session,
    alert_type: str,
    message: str,
    medicine_name: str | None = None,
    now: datetime | None = None,
) -> FamilyOutbox:
    """Persist a WhatsApp-style alert to FamilyOutbox and log it in AuditLog."""
    recipient_name, recipient_phone = get_primary_contact(db)
    wa_link = build_wa_link(recipient_phone, message)
    ts = now or india_now_naive()

    entry = FamilyOutbox(
        recipient_name=recipient_name,
        recipient_phone=recipient_phone,
        alert_type=alert_type,
        medicine_name=medicine_name,
        message=message,
        wa_link=wa_link,
        created_at=ts,
    )
    db.add(entry)
    db.add(
        AuditLog(
            event_type="family_alert" if alert_type != "refill" else "refill_alert",
            medicine_name=medicine_name,
            status=alert_type,
            reply_text=message,
            created_at=ts,
        )
    )
    db.flush()
    return entry


def create_missed_dose_alert(
    db: Session,
    event: DoseEvent,
    parent_label: str = "Papa",
    now: datetime | None = None,
) -> FamilyOutbox:
    """Create the 60-min post-3rd-reminder missed dose WhatsApp-style message."""
    med_label = event.medicine_name
    if event.medicine and event.medicine.strength:
        med_label = f"{event.medicine_name} {event.medicine.strength}".strip()
    message = f"{parent_label} did not confirm {med_label} today, please call once."
    return create_outbox_message(
        db=db,
        alert_type="missed_dose",
        message=message,
        medicine_name=event.medicine_name,
        now=now,
    )


def create_refill_alert(
    db: Session,
    medicine: Medicine,
    days_left: float,
    now: datetime | None = None,
) -> FamilyOutbox:
    """Record at most one refill reminder per saved medicine, including concurrent updates."""
    ts = now or india_now_naive()
    parent = _parent_label(db)
    med_label = f"{medicine.name} {medicine.strength}".strip()
    message = (
        f"Refill needed for {parent}: {med_label} has only {medicine.stock_count} "
        f"tablets left (~{days_left} days remaining). Please order soon."
    )
    recipient, phone = get_primary_contact(db)
    stmt = insert(FamilyOutbox).values(
        refill_medicine_id=medicine.id, recipient_name=recipient, recipient_phone=phone,
        alert_type="refill", medicine_name=medicine.name, message=message,
        wa_link=build_wa_link(phone, message), created_at=ts,
    ).on_conflict_do_nothing(index_elements=["refill_medicine_id"])
    if db.execute(stmt).rowcount:
        db.add(AuditLog(event_type="refill_alert", medicine_name=medicine.name,
                        status="refill", reply_text=message, created_at=ts))
    return db.query(FamilyOutbox).filter_by(refill_medicine_id=medicine.id).one()


def check_refill(db: Session, medicine: Medicine, now: datetime) -> None:
    days, low = medicine_stock_status(medicine)
    if medicine.active and low:
        create_refill_alert(db, medicine, days, now)


def create_medical_escalation_alert(
    db: Session,
    question: str,
    now: datetime | None = None,
) -> FamilyOutbox:
    """Create an alert to the adult child when the elder asks a medical question."""
    parent = _parent_label(db)
    message = (
        f"{parent} asked a medical question: \"{question}\". "
        "Khayal did not give medical advice. Please check with them or their doctor."
    )
    return create_outbox_message(
        db=db,
        alert_type="medical_question",
        message=message,
        now=now,
    )


def create_weekly_summary_alert(
    db: Session,
    summary_text: str,
    now: datetime | None = None,
) -> FamilyOutbox:
    """Store a weekly draft once for the same summary and recipient."""
    recipient, phone = get_primary_contact(db)
    existing = db.query(FamilyOutbox).filter_by(
        alert_type="weekly_summary", message=summary_text, recipient_name=recipient, recipient_phone=phone,
    ).first()
    if existing:
        return existing
    return create_outbox_message(
        db=db,
        alert_type="weekly_summary",
        message=summary_text,
        now=now,
    )
