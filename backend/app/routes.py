"""FastAPI API routes for Khayal voice-first medicine companion."""

from __future__ import annotations

import json
import re
from uuid import uuid4
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError
from sqlalchemy.orm import Session
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from .alerts import (
    build_wa_link,
    check_refill,
    create_medical_escalation_alert,
    create_refill_alert,
    create_weekly_summary_alert,
)
from .config import get_settings
from .database import get_db
from .demo import load_kamla_demo_data
from .inventory import medicine_stock_status, parse_times, set_medicine_stock
from .matcher import match_saved_medicine
from .models import AuditLog, DoseEvent, FamilyContact, FamilyOutbox, Medicine, UserProfile, VoiceSetupReceipt
from .parser import ParsedVoiceIntent, missing_setup_fields, normalize_intent, normalize_reply, parse_voice_utterance, setup_followup
from .spoken import spoken_food, spoken_number, spoken_strength, spoken_time
from .scheduler import (
    ensure_daily_schedule,
    evaluate_reminders,
    get_effective_now,
    mark_dose_taken,
    skip_dose,
    snooze_dose,
)
from .schemas import (
    AuditLogOut,
    DemoClockAdvanceIn,
    DoseActionIn,
    DoseEventOut,
    FamilyContactIn,
    FamilyContactOut,
    FamilyOutboxOut,
    MedicineIn,
    MedicineOut,
    MedicineUpdate,
    StockUpdateIn,
    UserProfileOut,
    UserProfileUpdate,
    VoiceInputIn,
    VoiceResponseOut,
    WeeklySummaryOut,
)
from .summary import (
    answer_finishing_soon,
    answer_last_night_taken,
    answer_today_due,
    compute_weekly_summary,
    to_medicine_out,
)

router = APIRouter(prefix="/api")


def _ensure_profile(db: Session) -> UserProfile:
    profile = db.query(UserProfile).first()
    if not profile:
        profile = UserProfile(name="Papa", age=70, preferred_language="hi")
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def _to_dose_out(ev: DoseEvent) -> DoseEventOut:
    med = ev.medicine
    return DoseEventOut(
        id=ev.id,
        medicine_id=ev.medicine_id,
        medicine_name=ev.medicine_name,
        strength=med.strength if med else "",
        dose=med.dose if med else 1,
        dose_unit=med.dose_unit if med else "tablet",
        food_instruction=med.food_instruction if med else "",
        photo=med.photo if med else None,
        dose_date=ev.dose_date,
        scheduled_time=ev.scheduled_time,
        spoken_time_hi=spoken_time(ev.scheduled_time, "hi"),
        spoken_time_en=spoken_time(ev.scheduled_time, "en"),
        scheduled_at=ev.scheduled_at,
        status=ev.status,
        words_heard=ev.words_heard,
        confidence=ev.confidence,
        reminder_attempt=ev.reminder_attempt,
        louder_repeated=ev.louder_repeated,
        last_reminded_at=ev.last_reminded_at,
        next_reminder_at=ev.next_reminder_at,
        alert_sent=ev.alert_sent,
        confirmed_at=ev.confirmed_at,
    )


@router.get("/health")
def health():
    settings = get_settings()
    return {"status": "ok", "ai_enabled": settings.ai_enabled}


@router.get("/profile", response_model=UserProfileOut)
def get_profile(db: Session = Depends(get_db)):
    profile = _ensure_profile(db)
    settings = get_settings()
    return UserProfileOut(
        id=profile.id,
        name=profile.name,
        age=profile.age,
        preferred_language=profile.preferred_language,
        demo_clock_enabled=profile.demo_clock_enabled,
        demo_time_iso=profile.demo_time_iso,
        ai_enabled=settings.ai_enabled,
    )


@router.patch("/profile", response_model=UserProfileOut)
def update_profile(payload: UserProfileUpdate, db: Session = Depends(get_db)):
    profile = _ensure_profile(db)
    if payload.name is not None:
        profile.name = payload.name.strip() or profile.name
    if payload.age is not None:
        profile.age = payload.age
    if payload.preferred_language is not None:
        profile.preferred_language = payload.preferred_language
    db.commit()
    db.refresh(profile)
    settings = get_settings()
    return UserProfileOut(
        id=profile.id,
        name=profile.name,
        age=profile.age,
        preferred_language=profile.preferred_language,
        demo_clock_enabled=profile.demo_clock_enabled,
        demo_time_iso=profile.demo_time_iso,
        ai_enabled=settings.ai_enabled,
    )


@router.post("/demo/load")
def load_demo(db: Session = Depends(get_db)):
    return load_kamla_demo_data(db)


@router.post("/demo/clock")
def advance_demo_clock(payload: DemoClockAdvanceIn, db: Session = Depends(get_db)):
    profile = _ensure_profile(db)
    if payload.enable is not None:
        profile.demo_clock_enabled = payload.enable

    current = get_effective_now(db)
    if payload.enable is False:
        new_now = current
    elif payload.set_iso:
        new_now = datetime.fromisoformat(payload.set_iso).replace(tzinfo=None)
        profile.demo_clock_enabled = True
    else:
        profile.demo_clock_enabled = True
        new_now = current + timedelta(minutes=payload.minutes)

    if profile.demo_clock_enabled:
        profile.demo_time_iso = new_now.isoformat()
    db.commit()

    eval_res = evaluate_reminders(db, now=new_now)
    # Every Sunday auto-generate weekly summary in FamilyOutbox if not already sent today
    sunday_alert = None
    if new_now.weekday() == 6:
        today_prefix = new_now.date().isoformat()
        already = [
            x
            for x in db.query(FamilyOutbox).filter(FamilyOutbox.alert_type == "weekly_summary").all()
            if x.created_at.strftime("%Y-%m-%d") == today_prefix
        ]
        if not already:
            summary = compute_weekly_summary(db, new_now)
            sunday_alert = create_weekly_summary_alert(db, summary.summary_text_en, now=new_now)
            db.commit()

    return {
        "demo_clock_enabled": profile.demo_clock_enabled,
        "demo_time_iso": new_now.isoformat(),
        "newly_due": [_to_dose_out(e) for e in eval_res["newly_due"]],
        "louder_repeats": [_to_dose_out(e) for e in eval_res["louder_repeats"]],
        "repeat_reminders": [_to_dose_out(e) for e in eval_res["repeat_reminders"]],
        "family_alerts_count": len(eval_res["family_alerts"]),
        "missed_dose_event_ids": [event.id for event in eval_res["missed_events"]],
        "sunday_summary_sent": sunday_alert is not None,
    }


@router.get("/medicines", response_model=list[MedicineOut])
def list_medicines(db: Session = Depends(get_db)):
    meds = db.query(Medicine).filter(Medicine.active.is_(True)).order_by(Medicine.id.asc()).all()
    return [to_medicine_out(m) for m in meds]


@router.post("/medicines", response_model=MedicineOut)
def create_medicine(payload: MedicineIn, db: Session = Depends(get_db)):
    med = Medicine(
        name=payload.name.strip(),
        strength=payload.strength.strip(),
        dose=payload.dose,
        dose_unit=payload.dose_unit.strip() or "tablet",
        times_json=json.dumps(payload.times),
        food_instruction=payload.food_instruction.strip() or "after breakfast",
        stock_count=payload.stock_count,
        photo=payload.photo,
        aliases=payload.aliases.strip(),
        active=True,
    )
    db.add(med)
    db.flush()
    now = get_effective_now(db)
    check_refill(db, med, now)
    db.add(
        AuditLog(
            event_type="medicine_added",
            medicine_name=med.name,
            status="saved",
            reply_text=f"{med.dose} {med.dose_unit} {med.name} {med.strength} at {', '.join(payload.times)}",
            created_at=now,
        )
    )
    db.commit()
    db.refresh(med)
    ensure_daily_schedule(db, target_date=now.date(), now=now)
    return to_medicine_out(med)


@router.patch("/medicines/{medicine_id}", response_model=MedicineOut)
def update_medicine(medicine_id: int, payload: MedicineUpdate, db: Session = Depends(get_db)):
    med = db.query(Medicine).filter(Medicine.id == medicine_id).first()
    if not med:
        raise HTTPException(status_code=404, detail="Medicine not found")
    if payload.name is not None:
        med.name = payload.name.strip()
    if payload.strength is not None:
        med.strength = payload.strength.strip()
    if payload.dose is not None:
        med.dose = payload.dose
    if payload.dose_unit is not None:
        med.dose_unit = payload.dose_unit.strip()
    now = get_effective_now(db)
    if payload.times is not None:
        med.times_json = json.dumps(payload.times)
        db.query(DoseEvent).filter(
            DoseEvent.medicine_id == med.id, DoseEvent.dose_date == now.date().isoformat(),
            DoseEvent.status == "pending", DoseEvent.scheduled_time.notin_(payload.times),
        ).delete(synchronize_session=False)
    if payload.food_instruction is not None:
        med.food_instruction = payload.food_instruction.strip()
    if payload.stock_count is not None:
        med.stock_count = payload.stock_count
    if payload.photo is not None:
        med.photo = payload.photo
    if payload.aliases is not None:
        med.aliases = payload.aliases
    if payload.active is not None:
        med.active = payload.active
    check_refill(db, med, now)
    db.commit()
    db.refresh(med)
    return to_medicine_out(med)


@router.delete("/medicines/{medicine_id}")
def delete_medicine(medicine_id: int, db: Session = Depends(get_db)):
    med = db.query(Medicine).filter(Medicine.id == medicine_id).first()
    if not med:
        raise HTTPException(status_code=404, detail="Medicine not found")
    # SQLite can reuse a deleted row ID. Keep the historical message, release its key.
    db.query(FamilyOutbox).filter_by(refill_medicine_id=med.id).update({"refill_medicine_id": None})
    db.delete(med)
    db.commit()
    return {"deleted": True}


@router.post("/medicines/{medicine_id}/stock", response_model=MedicineOut)
def update_medicine_stock(medicine_id: int, payload: StockUpdateIn, db: Session = Depends(get_db)):
    med = db.query(Medicine).filter(Medicine.id == medicine_id).first()
    if not med:
        raise HTTPException(status_code=404, detail="Medicine not found")
    now = get_effective_now(db)
    days_left, low_stock = set_medicine_stock(med, payload.stock_count)
    if low_stock:
        create_refill_alert(db, med, days_left, now=now)
    db.add(
        AuditLog(
            event_type="stock_updated",
            medicine_name=med.name,
            status="low_stock" if low_stock else "stocked",
            words_heard=payload.words_heard,
            reply_text=f"Stock set to {med.stock_count} (~{days_left} days)",
            created_at=now,
        )
    )
    db.commit()
    db.refresh(med)
    return to_medicine_out(med)


@router.get("/today")
def get_today_doses(db: Session = Depends(get_db)):
    now = get_effective_now(db)
    eval_res = evaluate_reminders(db, now=now)
    today_str = now.date().isoformat()
    events = (
        db.query(DoseEvent)
        .filter(DoseEvent.dose_date == today_str)
        .order_by(DoseEvent.scheduled_at.asc(), DoseEvent.id.asc())
        .all()
    )
    return {
        "effective_now": now.isoformat(),
        "events": [_to_dose_out(e) for e in events],
        "newly_due": [_to_dose_out(e) for e in eval_res["newly_due"]],
        "louder_repeats": [_to_dose_out(e) for e in eval_res["louder_repeats"]],
        "repeat_reminders": [_to_dose_out(e) for e in eval_res["repeat_reminders"]],
        "family_alerts_count": len(eval_res["family_alerts"]),
    }


@router.post("/doses/{event_id}/action")
def act_on_dose(event_id: int, payload: DoseActionIn, db: Session = Depends(get_db)):
    event = db.query(DoseEvent).filter(DoseEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Dose event not found")
    override_now = datetime.fromisoformat(payload.now_iso).replace(tzinfo=None) if payload.now_iso else None
    now = get_effective_now(db, override_now)

    if event.status not in ("pending", "due", "snoozed"):
        return {"event": _to_dose_out(event), "message_hi": "यह खुराक पहले ही दर्ज है।", "message_en": "This dose has already been recorded."}

    if payload.action == "taken":
        ev, days_left, low_stock = mark_dose_taken(
            db, event, now=now, words_heard=payload.words_heard, confidence=payload.confidence
        )
        if ev.status != "taken":
            return {"event": _to_dose_out(ev), "message_hi": "यह रिमाइंडर अब सक्रिय नहीं है।", "message_en": "This reminder is no longer active."}
        return {
            "event": _to_dose_out(ev),
            "days_left": days_left,
            "low_stock": low_stock,
            "message_hi": "ठीक है। खुराक ली गई के रूप में दर्ज है।",
            "message_en": "Well done, noted.",
        }
    if payload.action == "snooze":
        ev, max_reached = snooze_dose(
            db, event, now=now, words_heard=payload.words_heard, confidence=payload.confidence
        )
        return {
            "event": _to_dose_out(ev),
            "max_reached": max_reached,
            "message_hi": "एक घंटे में पुष्टि न होने पर परिवार के लिए मसौदा बनेगा।" if max_reached else "अगला रिमाइंडर पंद्रह मिनट में होगा।",
            "message_en": "If still unconfirmed in one hour, a family draft will be prepared." if max_reached else "The next reminder is in fifteen minutes.",
        }
    ev = skip_dose(db, event, now=now, words_heard=payload.words_heard, confidence=payload.confidence)
    return {
        "event": _to_dose_out(ev),
        "message_hi": "छोड़ी गई खुराक दर्ज है। ज़रूरत हो तो अपने डॉक्टर से पूछें।",
        "message_en": "Recorded as skipped. Is there any problem? Please check with your doctor if needed.",
    }


@router.get("/family/contact", response_model=FamilyContactOut | None)
def get_family_contact(db: Session = Depends(get_db)):
    return db.query(FamilyContact).order_by(FamilyContact.is_primary.desc(), FamilyContact.id.asc()).first()


@router.put("/family/contact", response_model=FamilyContactOut)
def upsert_family_contact(payload: FamilyContactIn, db: Session = Depends(get_db)):
    contact = db.query(FamilyContact).order_by(FamilyContact.is_primary.desc(), FamilyContact.id.asc()).first()
    if not contact:
        contact = FamilyContact(**payload.model_dump())
        db.add(contact)
    else:
        contact.name = payload.name
        contact.relation = payload.relation
        contact.phone = payload.phone
        contact.is_primary = payload.is_primary
    db.commit()
    db.refresh(contact)
    return contact


@router.get("/family/outbox", response_model=list[FamilyOutboxOut])
def get_family_outbox(db: Session = Depends(get_db)):
    entries = db.query(FamilyOutbox).order_by(FamilyOutbox.created_at.desc(), FamilyOutbox.id.desc()).all()
    medicines = {m.id: m for m in db.query(Medicine).filter(Medicine.active.is_(True)).all()}
    result = []
    for entry in entries:
        draft = FamilyOutboxOut.model_validate(entry, from_attributes=True)
        if entry.alert_type == "refill":
            med = medicines.get(entry.refill_medicine_id)
            draft.actionable = False
            if med:
                days, low = medicine_stock_status(med)
                if low:
                    draft.actionable = True
                    label = f"{med.name} {med.strength}".strip()
                    draft.current_message = (
                        f"Refill needed: {label} has only {med.stock_count} tablets left "
                        f"(~{days} days remaining). Please check the supply."
                    )
                    draft.current_wa_link = build_wa_link(entry.recipient_phone, draft.current_message)
        result.append(draft)
    return result


@router.get("/audit-log", response_model=list[AuditLogOut])
def get_audit_log(db: Session = Depends(get_db)):
    return db.query(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(150).all()


@router.get("/summary/weekly", response_model=WeeklySummaryOut)
def get_weekly_summary(db: Session = Depends(get_db)):
    now = get_effective_now(db)
    return compute_weekly_summary(db, now)


@router.post("/summary/weekly/send-sunday", response_model=FamilyOutboxOut)
def send_sunday_weekly_summary(db: Session = Depends(get_db)):
    now = get_effective_now(db)
    summary = compute_weekly_summary(db, now)
    item = create_weekly_summary_alert(db, summary.summary_text_en, now=now)
    db.commit()
    db.refresh(item)
    return item


def _setup_reply(
    db: Session, payload: VoiceInputIn, parsed: ParsedVoiceIntent, now: datetime, lang: str,
) -> VoiceResponseOut:
    previous = dict(payload.pending_setup or {})
    if parsed.intent in {"setup_medicine", "setup_incomplete"}:
        draft = dict(parsed.draft_fields)
    else:
        draft = dict(previous)
        if previous and parsed.intent not in {"confirm_yes", "confirm_no"}:
            draft.update(setup_followup(payload.transcript, previous))
    if parsed.intent == "confirm_no":
        msg = "Cancelled. No medicine was saved." if lang == "en" else "रद्द कर दिया गया। दवा दर्ज नहीं हुई।"
        return VoiceResponseOut(intent="setup_cancelled", reply_text=msg, reply_lang=lang, spoken_text=msg)
    if draft.get("_unsupported_frequency"):
        msg = (
            "Voice setup supports daily schedules only. Please check your existing instructions and use Schedule for a supported regimen."
            if lang == "en" else "आवाज़ से केवल रोज़ का समय दर्ज किया जा सकता है। अपनी पर्ची के निर्देश देखें।"
        )
        return VoiceResponseOut(intent="setup_incomplete", reply_text=msg, reply_lang=lang, spoken_text=msg)

    token = draft.setdefault("_token", uuid4().hex)
    missing = missing_setup_fields(draft)
    if missing and parsed.intent == "confirm_yes" and not previous.get("_token"):
        raise HTTPException(status_code=422, detail="Medicine setup draft is incomplete or invalid")
    if missing:
        prompts = {
            "name": ("What is the full name on the medicine strip?", "दवा के पत्ते पर पूरा नाम क्या है?"),
            "strength": ("What strength is printed on the strip?", "दवा के पत्ते पर कितनी ताकत लिखी है?"),
            "dose": ("How many tablets per dose, according to your instructions?", "आपके निर्देश के अनुसार हर बार कितनी गोली लेनी है?"),
            "exact time": ("What exact time or times? Include morning, evening, AM or PM.", "कितने बजे लेनी है? सुबह, दोपहर, शाम या रात भी बताइए।"),
            "food instruction": ("Should it be taken before food, after food, or with food, according to your instructions?", "आपके निर्देश के अनुसार इसे खाने से पहले, बाद में या साथ लेना है?"),
        }
        msg = prompts[missing[0]][0 if lang == "en" else 1]
        return VoiceResponseOut(
            intent="setup_incomplete", reply_text=msg, reply_lang=lang, spoken_text=msg,
            pending_setup=draft, extra={"missing_fields": missing},
        )

    try:
        details = MedicineIn.model_validate({**draft, "stock_count": draft.get("stock_count", 15)})
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail="Medicine setup draft is incomplete or invalid") from exc
    strength = spoken_strength(details.strength, lang)
    times = (" and " if lang == "en" else " और ").join(spoken_time(t, lang) for t in draft["times"])
    dose = spoken_number(int(draft["dose"]), lang)
    food = spoken_food(draft["food_instruction"], lang)
    regimen = (
        f"{draft['name']}, {strength}. {dose} {'tablet' if draft['dose'] == 1 else 'tablets'} daily at {times}, {food}."
        if lang == "en" else f"{draft['name']}, {strength}। रोज़ {times}, {dose} गोली, {food}।"
    )
    if parsed.intent == "confirm_yes" and "bhej" not in normalize_intent(payload.transcript):
        if not previous.get("_token") or not re.fullmatch(r"[0-9a-f]{32}", str(token)):
            raise HTTPException(status_code=422, detail="A valid setup draft is required")
        receipt = db.execute(
            sqlite_insert(VoiceSetupReceipt).values(token=token).on_conflict_do_nothing()
        )
        if receipt.rowcount:
            med = Medicine(**details.model_dump(exclude={"times"}), times_json=json.dumps(details.times), active=True)
            db.add(med)
            db.flush()
            check_refill(db, med, now)
            db.add(AuditLog(
                event_type="medicine_added", medicine_name=med.name, status="saved",
                words_heard=payload.transcript, reply_text=f"Confirmed & saved {med.name} {med.strength}", created_at=now,
            ))
            ensure_daily_schedule(db, target_date=now.date(), now=now, commit=False)
        db.commit()
        msg = f"Saved. {regimen}" if lang == "en" else f"दवा दर्ज हो गई। {regimen}"
        return VoiceResponseOut(intent="medicine_saved", reply_text=msg, reply_lang=lang, spoken_text=msg)

    prompt = (
        "Check your medicine strip. Say Yes to save, or No to cancel."
        if lang == "en" else "दवा के पत्ते से मिलाएँ। दर्ज करने के लिए हाँ कहें। रद्द करने के लिए नहीं कहें।"
    )
    return VoiceResponseOut(
        intent="setup_confirm_pending" if previous else "setup_medicine", reply_text=f"{regimen} {prompt}",
        reply_lang=lang, spoken_text=f"{regimen} {prompt}", needs_confirmation=True,
        ask_strip_photo=True, pending_setup=draft,
    )


@router.post("/voice/process", response_model=VoiceResponseOut)
def process_voice(payload: VoiceInputIn, db: Session = Depends(get_db)):
    """Process a spoken transcript through deterministic safety rules, state machine, and optional Gemini NLU."""
    profile = _ensure_profile(db)
    override_now = datetime.fromisoformat(payload.now_iso).replace(tzinfo=None) if payload.now_iso else None
    now = get_effective_now(db, override_now)
    saved_meds = db.query(Medicine).filter(Medicine.active.is_(True)).all()
    saved_names = [m.name for m in saved_meds]

    today_str = now.date().isoformat()
    due_events = db.query(DoseEvent).filter(
        DoseEvent.dose_date == today_str, DoseEvent.status.in_(["due", "snoozed"])
    )
    if payload.active_dose_event_id:
        active_event = due_events.filter(DoseEvent.id == payload.active_dose_event_id).first()
    else:
        active_event = None

    parsed = parse_voice_utterance(
        transcript=payload.transcript,
        confidence=payload.confidence,
        saved_medicine_names=saved_names,
        has_active_reminder=active_event is not None,
        has_pending_setup=payload.pending_setup is not None,
        has_pending_disambiguation=payload.pending_disambiguation is not None,
    )
    preferred = payload.preferred_language or profile.preferred_language
    lang = parsed.detected_user_lang if preferred == "hinglish" else preferred
    if lang not in ("hi", "en"):
        lang = "hi"

    # 1. Noise / low confidence -> NEVER guess!
    if parsed.intent == "noise_unclear":
        msg = ("Your words were unclear. Please speak again or type your request." if lang == "en"
               else "माफ़ कीजिए, आपकी बात स्पष्ट नहीं हुई। कृपया दोबारा बोलें या लिखें।")
        db.add(
            AuditLog(
                event_type="voice_query",
                status="noise_unclear",
                words_heard=payload.transcript,
                reply_text=msg,
                created_at=now,
            )
        )
        db.commit()
        return VoiceResponseOut(
            intent="noise_unclear",
            reply_text=msg,
            reply_lang=lang,
            spoken_text=msg,
            needs_repeat=True,
            show_noise_buttons=True,
            pending_setup=payload.pending_setup,
            pending_disambiguation=payload.pending_disambiguation,
            active_dose_event=_to_dose_out(active_event) if active_event else None,
        )

    # 2. Language switch
    if parsed.intent == "set_language" and parsed.target_language:
        profile.preferred_language = parsed.target_language
        msg = (
            "अब जवाब हिन्दी में मिलेंगे।" if parsed.target_language == "hi"
            else "Replies will be in Indian English." if parsed.target_language == "en"
            else "हिंग्लिश चुनी गई है। आप हिन्दी और अंग्रेज़ी मिलाकर बोल सकते हैं।"
        )
        db.add(
            AuditLog(
                event_type="language_changed",
                status=parsed.target_language,
                words_heard=payload.transcript,
                reply_text=msg,
                created_at=now,
            )
        )
        db.commit()
        return VoiceResponseOut(
            intent="set_language",
            reply_text=msg,
            reply_lang="en" if parsed.target_language == "en" else "hi",
            spoken_text=msg,
            updated_language=parsed.target_language,
            pending_setup=payload.pending_setup,
            pending_disambiguation=payload.pending_disambiguation,
        )

    # 3. Medical advice guardrail
    if parsed.intent == "medical_advice":
        msg = (
            "Please ask your doctor or pharmacist about that medicine question. Should I prepare a message for your family?"
            if lang == "en"
            else "दवा या खुराक बदलने से पहले अपने डॉक्टर या फ़ार्मासिस्ट से पूछें। क्या परिवार के लिए एक संदेश का मसौदा तैयार करें?"
        )
        db.add(
            AuditLog(
                event_type="medical_guardrail",
                status="blocked",
                words_heard=payload.transcript,
                reply_text=msg,
                created_at=now,
            )
        )
        db.commit()
        return VoiceResponseOut(
            intent="medical_advice",
            reply_text=msg,
            reply_lang=lang,
            spoken_text=msg,
            offer_message_son=True,
            pending_disambiguation={"type": "offer_message_son", "question": payload.transcript},
            pending_setup=payload.pending_setup,
            active_dose_event=_to_dose_out(active_event) if active_event else None,
        )

    # 4. Pending disambiguation / escalation confirmation
    if payload.pending_disambiguation:
        pending_d = payload.pending_disambiguation
        dtype = pending_d.get("type")

        if dtype == "offer_message_son":
            if parsed.intent == "confirm_yes":
                create_medical_escalation_alert(db, pending_d.get("question", payload.transcript), now=now)
                db.commit()
                msg = (
                    "I saved a message in the Family Outbox for you to share."
                    if lang == "en"
                    else "संदेश का मसौदा परिवार की सूची में है। आप उसे खोलकर भेज सकते हैं।"
                )
                return VoiceResponseOut(intent="family_messaged", reply_text=msg, reply_lang=lang, spoken_text=msg)
            if parsed.intent == "confirm_no":
                msg = "Okay, not sending a message." if lang == "en" else "ठीक है। संदेश का मसौदा नहीं बनाया गया।"
                return VoiceResponseOut(intent="cancelled", reply_text=msg, reply_lang=lang, spoken_text=msg)

        if dtype == "medicine_choice":
            if parsed.intent == "confirm_no":
                msg = "Okay, cancelled." if lang == "en" else "ठीक है। रद्द कर दिया गया।"
                return VoiceResponseOut(intent="cancelled", reply_text=msg, reply_lang=lang, spoken_text=msg)
            candidates = [m for m in saved_meds if m.name in pending_d.get("candidates", [])]
            chosen = None
            if len(candidates) == 1 and parsed.intent == "confirm_yes":
                chosen = candidates[0]
            else:
                named = [m for m in candidates if normalize_reply(m.name) == normalize_reply(payload.transcript)]
                if len(named) == 1:
                    chosen = named[0]
            if chosen is not None:
                action = pending_d.get("action", "dose_taken")
                if action == "refill_stock":
                    cnt = int(pending_d.get("stock_count", 10))
                    days_left, low_stock = set_medicine_stock(chosen, cnt)
                    if low_stock:
                        create_refill_alert(db, chosen, days_left, now=now)
                    db.commit()
                    msg = (
                        f"Updated {chosen.name} to {cnt} tablets (~{days_left} days)."
                        if lang == "en"
                        else f"{chosen.name} की {spoken_number(cnt, lang)} गोली दर्ज हैं। लगभग {spoken_number(days_left, lang)} दिन की दवा बची है।"
                    )
                    if low_stock:
                        msg += (
                            " Stock is below 5 days. I saved a refill draft in the Family Outbox."
                            if lang == "en"
                            else " पाँच दिन से कम की दवा बची है। परिवार के लिए मसौदा तैयार है।"
                        )
                    return VoiceResponseOut(intent="refill_stock", reply_text=msg, reply_lang=lang, spoken_text=msg)
                return _execute_dose_action_for_medicine(
                    db, chosen, action, now, payload.transcript, payload.confidence, lang
                )
            if candidates:
                names = [m.name for m in candidates]
                msg = (
                    f"Please select {' or '.join(names)}, or say No to cancel."
                    if lang == "en" else f"{' ya '.join(names)} chunein. Radd karne ke liye Nahi bolein."
                )
                return VoiceResponseOut(
                    intent="disambiguate_medicine", reply_text=msg, reply_lang=lang, spoken_text=msg,
                    candidates=names, pending_disambiguation=pending_d,
                )

    if payload.pending_setup or parsed.intent in {"setup_medicine", "setup_incomplete"}:
        return _setup_reply(db, payload, parsed, now, lang)

    # Read-only questions use live inventory and scheduled dose data.
    if parsed.intent == "query_next_dose":
        ensure_daily_schedule(db, target_date=now.date(), now=now)
        events = db.query(DoseEvent).filter(
            DoseEvent.dose_date == today_str, DoseEvent.status.in_(["pending", "due", "snoozed"])
        ).all()
        options = [
            (ev.next_reminder_at if ev.status == "snoozed" and ev.next_reminder_at else ev.scheduled_at,
             ev.medicine_name, ev.medicine.strength if ev.medicine else "")
            for ev in events
        ]
        tomorrow = now.date() + timedelta(days=1)
        options.extend(
            (datetime.fromisoformat(f"{tomorrow.isoformat()}T{time}"), med.name, med.strength)
            for med in saved_meds for time in parse_times(med.times_json)
        )
        if options:
            at, name, strength = min(options)
            when = spoken_time(at.strftime("%H:%M"), lang)
            if at.date() > now.date():
                when = ("Tomorrow " if lang == "en" else "कल ") + when
            ans = f"Next: {name} {strength} at {when}." if lang == "en" else f"अगली दवा {name} {strength}, {when}।"
        else:
            ans = "There are no scheduled medicines." if lang == "en" else "अभी कोई दवा तय नहीं है."
        return VoiceResponseOut(intent=parsed.intent, reply_text=ans, reply_lang=lang, spoken_text=ans)

    if parsed.intent == "query_stock":
        match = match_saved_medicine(normalize_intent(payload.transcript), saved_meds)
        if match.status == "matched" and match.medicine and match.score >= 0.90:
            med = match.medicine
            ans = (
                f"{med.name} has {spoken_number(med.stock_count, lang)} tablets left."
                if lang == "en" else f"{med.name} की {spoken_number(med.stock_count, lang)} गोली बची हैं।"
            )
        else:
            ans = "Which saved medicine do you mean?" if lang == "en" else "आप किस दर्ज दवा की बची गोलियाँ जानना चाहते हैं?"
        return VoiceResponseOut(intent=parsed.intent, reply_text=ans, reply_lang=lang, spoken_text=ans)

    # 6. Questions (Step 4)
    if parsed.intent in {"query_today_due", "query_today_schedule"}:
        ensure_daily_schedule(db, target_date=now.date(), now=now)
        ans = answer_today_due(db, now, lang, remaining=parsed.intent == "query_today_due")
        db.add(AuditLog(event_type="voice_query", status="query_today_due", words_heard=payload.transcript, reply_text=ans, created_at=now))
        db.commit()
        return VoiceResponseOut(intent=parsed.intent, reply_text=ans, reply_lang=lang, spoken_text=ans)

    if parsed.intent == "query_finishing_soon":
        ans = answer_finishing_soon(db, lang)
        db.add(AuditLog(event_type="voice_query", status="query_finishing_soon", words_heard=payload.transcript, reply_text=ans, created_at=now))
        db.commit()
        return VoiceResponseOut(intent="query_finishing_soon", reply_text=ans, reply_lang=lang, spoken_text=ans)

    if parsed.intent == "query_last_night":
        ans = answer_last_night_taken(db, now, lang)
        db.add(AuditLog(event_type="voice_query", status="query_last_night", words_heard=payload.transcript, reply_text=ans, created_at=now))
        db.commit()
        return VoiceResponseOut(intent="query_last_night", reply_text=ans, reply_lang=lang, spoken_text=ans)

    # 7. Refill stock update (Step 5)
    if parsed.intent == "refill_stock" and parsed.stock_count is not None:
        m_res = match_saved_medicine(normalize_intent(parsed.medicine_query), saved_meds)
        if m_res.status == "not_found":
            names = ", ".join(m.name for m in saved_meds)
            msg = (
                f"Which medicine has {parsed.stock_count} tablets left? Your saved medicines are: {names}."
                if lang == "en"
                else f"किस दवा की {spoken_number(parsed.stock_count, lang)} गोली बची हैं? दर्ज दवाएँ: {names}।"
            )
            return VoiceResponseOut(
                intent="disambiguate_medicine",
                reply_text=msg,
                reply_lang=lang,
                spoken_text=msg,
                candidates=saved_names,
                pending_disambiguation={
                    "type": "medicine_choice",
                    "action": "refill_stock",
                    "stock_count": parsed.stock_count,
                    "candidates": saved_names,
                },
            )
        if m_res.status == "ambiguous" or (m_res.status == "matched" and m_res.score < 0.90):
            c_names = [c.name for c in m_res.candidates]
            msg = (
                f"Did you mean {' or '.join(c_names)}?"
                if lang == "en"
                else f"क्या आपका मतलब {' या '.join(c_names)} है?"
            )
            return VoiceResponseOut(
                intent="disambiguate_medicine",
                reply_text=msg,
                reply_lang=lang,
                spoken_text=msg,
                candidates=c_names,
                pending_disambiguation={
                    "type": "medicine_choice",
                    "action": "refill_stock",
                    "stock_count": parsed.stock_count,
                    "candidates": c_names,
                },
            )
        med = m_res.medicine
        assert med is not None
        days_left, low_stock = set_medicine_stock(med, parsed.stock_count)
        if low_stock:
            create_refill_alert(db, med, days_left, now=now)
        db.add(
            AuditLog(
                event_type="stock_updated",
                medicine_name=med.name,
                status="low_stock" if low_stock else "stocked",
                words_heard=payload.transcript,
                reply_text=f"{med.name} stock updated to {parsed.stock_count}",
                created_at=now,
            )
        )
        db.commit()
        msg = (
            f"{med.name} has {parsed.stock_count} tablets left, about {days_left} days."
            if lang == "en"
            else f"{med.name} की {spoken_number(parsed.stock_count, lang)} गोली दर्ज हैं। लगभग {spoken_number(days_left, lang)} दिन की दवा बची है।"
        )
        if low_stock:
            msg += (
                " That is below 5 days, so I created a refill reminder for your family."
                if lang == "en"
                else " Yeh 5 din se kam hai. Family Outbox mein refill draft save hai."
            )
        return VoiceResponseOut(intent="refill_stock", reply_text=msg, reply_lang=lang, spoken_text=msg)

    # 8. Dose confirmation (taken / snooze / skip)
    if parsed.intent in ("dose_taken", "dose_snooze", "dose_skip"):
        query = normalize_intent(parsed.medicine_query)
        match = match_saved_medicine(query, saved_meds)
        if payload.active_dose_event_id is not None or parsed.unnamed_dose:
            if active_event and (
                parsed.unnamed_dose or
                (match.status == "matched" and match.score >= 0.90 and match.medicine.id == active_event.medicine_id)
            ):
                return _execute_dose_action_on_event(
                    db, active_event, parsed.intent, now, payload.transcript, payload.confidence, lang
                )
            msg = (
                "Please choose the exact dose in Today, or use the buttons on its reminder."
                if lang == "en" else "कृपया आज की सूची में सही खुराक चुनें या उसके रिमाइंडर के बटन दबाएँ।"
            )
            return VoiceResponseOut(
                intent="medicine_not_found", reply_text=msg, reply_lang=lang, spoken_text=msg,
                show_noise_buttons=active_event is not None,
                active_dose_event=_to_dose_out(active_event) if active_event else None,
            )
        m_res = match
        if m_res.status == "ambiguous" or (m_res.status == "matched" and m_res.score < 0.90):
            c_names = [c.name for c in m_res.candidates]
            msg = (
                f"Did you mean {' or '.join(c_names)}?"
                if lang == "en"
                else f"Kya aap {' ya '.join(c_names)} bol rahe hain?"
            )
            return VoiceResponseOut(
                intent="disambiguate_medicine",
                reply_text=msg,
                reply_lang=lang,
                spoken_text=msg,
                candidates=c_names,
                pending_disambiguation={
                    "type": "medicine_choice",
                    "action": parsed.intent,
                    "candidates": c_names,
                },
            )
        if m_res.status == "matched" and m_res.medicine is not None:
            return _execute_dose_action_for_medicine(
                db, m_res.medicine, parsed.intent, now, payload.transcript, payload.confidence, lang
            )
        msg = (
            "I could not find that medicine on your saved list. Which medicine do you mean?"
            if lang == "en"
            else "यह दवा आपकी सूची में नहीं मिली। कृपया पत्ते पर लिखा नाम बोलें।"
        )
        return VoiceResponseOut(intent="medicine_not_found", reply_text=msg, reply_lang=lang, spoken_text=msg)

    # Recognition succeeded, but the transcript did not identify a safe action.
    if active_event:
        msg = ("Did you take this dose, or should I remind you later? You can also use the buttons."
               if lang == "en" else "क्या आपने यह खुराक ली, या बाद में याद दिलाएँ? आप नीचे दिए बटन भी दबा सकते हैं।")
    else:
        msg = ("I heard you, but couldn’t match the request. Try asking about today’s medicines or choose an example."
               if lang == "en" else "आपकी बात सुन ली गई, लेकिन अनुरोध पहचान में नहीं आया। आज की दवाओं के बारे में पूछें या कोई उदाहरण चुनें।")
    return VoiceResponseOut(
        intent="unknown",
        reply_text=msg,
        reply_lang=lang,
        spoken_text=msg,
        needs_repeat=True,
        show_noise_buttons=active_event is not None,
        active_dose_event=_to_dose_out(active_event) if active_event else None,
    )


def _execute_dose_action_for_medicine(
    db: Session,
    medicine: Medicine,
    action: str,
    now: datetime,
    transcript: str,
    confidence: float | None,
    lang: str,
) -> VoiceResponseOut:
    today_str = now.date().isoformat()
    ensure_daily_schedule(db, target_date=now.date(), now=now)
    events = (
        db.query(DoseEvent)
        .filter(
            DoseEvent.medicine_id == medicine.id,
            DoseEvent.dose_date == today_str,
            DoseEvent.status.in_(["due", "snoozed"]),
        )
        .order_by(DoseEvent.scheduled_at.asc())
        .limit(2).all()
    )
    if len(events) > 1:
        msg = ("There is more than one dose. Choose the exact dose in Today." if lang == "en"
               else "एक से अधिक खुराक बाकी हैं। कृपया आज की सूची में सही खुराक चुनें।")
        return VoiceResponseOut(intent="ambiguous_dose", reply_text=msg, reply_lang=lang, spoken_text=msg)
    if not events:
        msg = (
            f"{medicine.name} has no pending dose right now."
            if lang == "en"
            else f"{medicine.name} की अभी कोई खुराक बाकी नहीं है।"
        )
        return VoiceResponseOut(intent="already_done", reply_text=msg, reply_lang=lang, spoken_text=msg)
    return _execute_dose_action_on_event(db, events[0], action, now, transcript, confidence, lang)


def _execute_dose_action_on_event(
    db: Session,
    event: DoseEvent,
    action: str,
    now: datetime,
    transcript: str,
    confidence: float | None,
    lang: str,
) -> VoiceResponseOut:
    if action == "dose_taken":
        ev, days_left, low_stock = mark_dose_taken(
            db, event, now=now, words_heard=transcript, confidence=confidence
        )
        if ev.status != "taken":
            msg = "This reminder is no longer active." if lang == "en" else "यह रिमाइंडर अब सक्रिय नहीं है।"
            return VoiceResponseOut(intent="already_done", reply_text=msg, reply_lang=lang, spoken_text=msg)
        msg = (
            f"Well done, {ev.medicine_name} noted."
            if lang == "en"
            else f"{ev.medicine_name} की खुराक ली गई के रूप में दर्ज है।"
        )
        if low_stock:
            msg += (
                f" Only {days_left} days left, a refill draft is ready in the Family Outbox."
                if lang == "en"
                else f" लगभग {spoken_number(days_left, lang)} दिन की दवा बची है। परिवार के लिए मसौदा तैयार है।"
            )
        return VoiceResponseOut(
            intent="dose_taken",
            reply_text=msg,
            reply_lang=lang,
            spoken_text=msg,
            active_dose_event=_to_dose_out(ev),
        )
    if action == "dose_snooze":
        ev, max_reached = snooze_dose(db, event, now=now, words_heard=transcript, confidence=confidence)
        msg = (
            "The last reminder is postponed. If still unconfirmed in one hour, a family draft will be prepared."
            if max_reached and lang == "en" else "आखिरी रिमाइंडर टाल दिया गया है। एक घंटे में पुष्टि न होने पर परिवार के लिए मसौदा बनेगा।"
            if max_reached else "Okay. The next reminder is in fifteen minutes."
            if lang == "en" else "ठीक है। अगला रिमाइंडर पंद्रह मिनट में होगा।"
        )
        return VoiceResponseOut(
            intent="dose_snooze",
            reply_text=msg,
            reply_lang=lang,
            spoken_text=msg,
            active_dose_event=_to_dose_out(ev),
        )
    ev = skip_dose(db, event, now=now, words_heard=transcript, confidence=confidence)
    msg = (
        f"Recorded {ev.medicine_name} as skipped. Is there any problem? Should I prepare a message for your family?"
        if lang == "en"
        else f"{ev.medicine_name} की खुराक छोड़ी गई के रूप में दर्ज है। क्या परिवार के लिए संदेश का मसौदा तैयार करें?"
    )
    return VoiceResponseOut(
        intent="dose_skip",
        reply_text=msg,
        reply_lang=lang,
        spoken_text=msg,
        offer_message_son=True,
        pending_disambiguation={"type": "offer_message_son", "question": f"Skipped {ev.medicine_name}: {transcript}"},
        active_dose_event=_to_dose_out(ev),
    )
