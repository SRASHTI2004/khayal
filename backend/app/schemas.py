"""Pydantic schemas for Khayal API requests and responses."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field, field_validator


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
    strength: str = Field(..., min_length=1)
    dose: int = Field(..., ge=1, le=10)
    dose_unit: str = "tablet"
    times: list[str] = Field(..., min_length=1)
    food_instruction: str = Field(..., min_length=1)
    stock_count: int = Field(..., ge=0)
    photo: Optional[str] = None
    aliases: str = ""

    @field_validator("name", "strength", "food_instruction")
    @classmethod
    def require_nonblank_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("This field cannot be blank")
        return value.strip()

    @field_validator("times")
    @classmethod
    def require_exact_times(cls, value: list[str]) -> list[str]:
        if not value or any(
            len(time) != 5
            or time[2] != ":"
            or not time[:2].isdigit()
            or not time[3:].isdigit()
            or int(time[:2]) > 23
            or int(time[3:]) > 59
            for time in value
        ):
            raise ValueError("Times must use 24-hour HH:MM format")
        if len(set(value)) != len(value):
            raise ValueError("Schedule times must be unique")
        return value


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

    @field_validator("times")
    @classmethod
    def validate_exact_times(cls, value: Optional[list[str]]) -> Optional[list[str]]:
        if value is None:
            return value
        return MedicineIn.require_exact_times(value)


class MedicineOut(BaseModel):
    spoken_times_hi: list[str] = Field(default_factory=list)
    spoken_times_en: list[str] = Field(default_factory=list)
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
    spoken_time_hi: str = ""
    spoken_time_en: str = ""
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
    actionable: bool = True
    current_message: Optional[str] = None
    current_wa_link: Optional[str] = None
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
    preferred_language: Optional[LanguageCode] = None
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


class SummaryDay(BaseModel):
    date: str
    elapsed: int
    on_time: int


class WeeklySummaryOut(BaseModel):
    days: list[SummaryDay]
    start_date: str
    end_date: str
    elapsed_count: int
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
    spoken_summary_en: str
    spoken_summary_hi: str
    spoken_summary_hinglish: str


class DemoClockAdvanceIn(BaseModel):
    minutes: int = Field(default=15, ge=0, le=10080)
    set_iso: Optional[str] = None
    enable: Optional[bool] = None
