"""Pydantic schemas for Khayal API requests and responses."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


LanguageCode = Literal["hi", "en", "hinglish"]
DoseStatus = Literal["pending", "due", "snoozed", "taken", "skipped", "missed"]


class UserProfileOut(BaseModel):
    id: int
    name: str
    age: int
    preferred_language: str
    demo_clock_enabled: bool
    demo_time_iso: Optional[str] = None
    ai_enabled: bool = False


class UserProfileUpdate(BaseModel):
    name: Optional[str] = None
    age: Optional[int] = None
    preferred_language: Optional[LanguageCode] = None


class FamilyContactIn(BaseModel):
    name: str
    relation: str = "Son"
    phone: str
    is_primary: bool = True


class FamilyContactOut(FamilyContactIn):
    id: int
    created_at: datetime


class MedicineIn(BaseModel):
    name: str = Field(..., min_length=1)
    strength: str = ""
    dose: int = Field(default=1, ge=1, le=10)
    dose_unit: str = "tablet"
    times: list[str] = Field(default_factory=lambda: ["08:00"])
    food_instruction: str = "after breakfast"
    stock_count: int = Field(default=15, ge=0)
    photo: Optional[str] = None
    aliases: str = ""


class MedicineUpdate(BaseModel):
    name: Optional[str] = None
    strength: Optional[str] = None
    dose: Optional[int] = Field(default=None, ge=1, le=10)
    dose_unit: Optional[str] = None
    times: Optional[list[str]] = None
    food_instruction: Optional[str] = None
    stock_count: Optional[int] = Field(default=None, ge=0)
    photo: Optional[str] = None
    aliases: Optional[str] = None
    active: Optional[bool] = None


class MedicineOut(BaseModel):
    id: int
    name: str
    strength: str
    dose: int
    dose_unit: str
    times: list[str]
    food_instruction: str
    stock_count: int
    days_left: float
    low_stock: bool
    photo: Optional[str] = None
    aliases: str = ""
    active: bool
    created_at: datetime


class DoseEventOut(BaseModel):
    id: int
    medicine_id: int
    medicine_name: str
    strength: str = ""
    dose: int = 1
    dose_unit: str = "tablet"
    food_instruction: str = ""
    photo: Optional[str] = None
    dose_date: str
    scheduled_time: str
    scheduled_at: datetime
    status: str
    words_heard: str
    confidence: Optional[float] = None
    reminder_attempt: int
    louder_repeated: bool
    last_reminded_at: Optional[datetime] = None
    next_reminder_at: Optional[datetime] = None
    alert_sent: bool
    confirmed_at: Optional[datetime] = None


class DoseActionIn(BaseModel):
    action: Literal["taken", "snooze", "skip"]
    words_heard: str = ""
    confidence: Optional[float] = None
    now_iso: Optional[str] = None


class StockUpdateIn(BaseModel):
    stock_count: int = Field(..., ge=0)
    words_heard: str = ""


class AuditLogOut(BaseModel):
    id: int
    event_type: str
    medicine_name: Optional[str] = None
    status: Optional[str] = None
    words_heard: Optional[str] = None
    reply_text: Optional[str] = None
    created_at: datetime


class FamilyOutboxOut(BaseModel):
    id: int
    recipient_name: str
    recipient_phone: str
    alert_type: str
    medicine_name: Optional[str] = None
    message: str
    wa_link: str
    created_at: datetime


class VoiceInputIn(BaseModel):
    transcript: str = ""
    confidence: Optional[float] = None
    active_dose_event_id: Optional[int] = None
    pending_setup: Optional[dict[str, Any]] = None
    pending_disambiguation: Optional[dict[str, Any]] = None
    now_iso: Optional[str] = None


class VoiceResponseOut(BaseModel):
    intent: str
    reply_text: str
    reply_lang: str
    spoken_text: str
    needs_confirmation: bool = False
    needs_repeat: bool = False
    show_noise_buttons: bool = False
    ask_strip_photo: bool = False
    offer_message_son: bool = False
    pending_setup: Optional[dict[str, Any]] = None
    pending_disambiguation: Optional[dict[str, Any]] = None
    candidates: list[str] = Field(default_factory=list)
    updated_language: Optional[str] = None
    active_dose_event: Optional[DoseEventOut] = None
    extra: dict[str, Any] = Field(default_factory=dict)


class WeeklySummaryOut(BaseModel):
    start_date: str
    end_date: str
    total_scheduled: int
    taken_on_time: int
    taken_total: int
    missed_count: int
    skipped_count: int
    pending_count: int
    adherence_percent: int
    refill_medicines: list[MedicineOut]
    summary_text_hi: str
    summary_text_en: str


class DemoClockAdvanceIn(BaseModel):
    minutes: int = Field(default=15, ge=0, le=10080)
    set_iso: Optional[str] = None
    enable: Optional[bool] = None
