"""SQLAlchemy ORM models for Khayal."""

from __future__ import annotations

from datetime import datetime
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from .database import Base
from .timeutils import india_now_naive


class UserProfile(Base):
    """Primary elder user settings and demo clock state."""

    __tablename__ = "user_profile"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False, default="Papa")
    age = Column(Integer, nullable=False, default=70)
    preferred_language = Column(String(20), nullable=False, default="hi")  # hi | en | hinglish
    demo_clock_enabled = Column(Boolean, nullable=False, default=False)
    demo_time_iso = Column(String(64), nullable=True)
    updated_at = Column(DateTime, nullable=False, default=india_now_naive, onupdate=india_now_naive)


class FamilyContact(Base):
    """Adult child or caregiver contact for WhatsApp-style outbox alerts."""

    __tablename__ = "family_contacts"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    relation = Column(String(60), nullable=False, default="Son")
    phone = Column(String(32), nullable=False)
    is_primary = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=india_now_naive)


class Medicine(Base):
    """Saved medicine entry belonging to the user."""

    __tablename__ = "medicines"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(160), nullable=False, index=True)
    strength = Column(String(64), nullable=False, default="")
    dose = Column(Integer, nullable=False, default=1)
    dose_unit = Column(String(32), nullable=False, default="tablet")
    times_json = Column(Text, nullable=False, default='["08:00"]')
    food_instruction = Column(String(120), nullable=False, default="after breakfast")
    stock_count = Column(Integer, nullable=False, default=15)
    photo = Column(Text, nullable=True)
    aliases = Column(Text, nullable=False, default="")
    active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=india_now_naive)

    dose_events = relationship("DoseEvent", back_populates="medicine", cascade="all, delete-orphan")


class DoseEvent(Base):
    """Scheduled or logged dose occurrence with reminder state and voice transcript."""

    __tablename__ = "dose_events"

    id = Column(Integer, primary_key=True, index=True)
    medicine_id = Column(Integer, ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False, index=True)
    medicine_name = Column(String(160), nullable=False)
    dose_date = Column(String(16), nullable=False, index=True)  # YYYY-MM-DD
    scheduled_time = Column(String(8), nullable=False)  # HH:MM
    scheduled_at = Column(DateTime, nullable=False, index=True)
    status = Column(String(24), nullable=False, default="pending", index=True)
    words_heard = Column(Text, nullable=False, default="")
    confidence = Column(Float, nullable=True)
    reminder_attempt = Column(Integer, nullable=False, default=0)
    louder_repeated = Column(Boolean, nullable=False, default=False)
    last_reminded_at = Column(DateTime, nullable=True)
    next_reminder_at = Column(DateTime, nullable=True)
    alert_sent = Column(Boolean, nullable=False, default=False)
    confirmed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=india_now_naive)

    medicine = relationship("Medicine", back_populates="dose_events")


class AuditLog(Base):
    """Immutable family-visible audit trail of all dose events, alerts, and voice actions."""

    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    event_type = Column(String(48), nullable=False, index=True)
    medicine_name = Column(String(160), nullable=True)
    status = Column(String(32), nullable=True)
    words_heard = Column(Text, nullable=True)
    reply_text = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=india_now_naive, index=True)


class FamilyOutbox(Base):
    """Simulated WhatsApp outbox messages with ready-to-open wa.me links."""

    __tablename__ = "family_outbox"

    id = Column(Integer, primary_key=True, index=True)
    refill_medicine_id = Column(Integer, unique=True, nullable=True)
    recipient_name = Column(String(120), nullable=False)
    recipient_phone = Column(String(32), nullable=False)
    alert_type = Column(String(48), nullable=False, index=True)
    medicine_name = Column(String(160), nullable=True)
    message = Column(Text, nullable=False)
    wa_link = Column(Text, nullable=False)
    created_at = Column(DateTime, nullable=False, default=india_now_naive, index=True)


class VoiceSetupReceipt(Base):
    """Idempotency receipt for a confirmed voice draft."""

    __tablename__ = "voice_setup_receipts"

    token = Column(String(32), primary_key=True)
