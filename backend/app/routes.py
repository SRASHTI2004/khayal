"""FastAPI API routes for Khayal voice-first medicine companion."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .alerts import (
    check_refill,
    create_medical_escalation_alert,
    create_refill_alert,
    create_weekly_summary_alert,
)
from .config import get_settings
from .database import get_db
from .demo import load_kamla_demo_data
from .inventory import parse_times, set_medicine_stock
from .matcher import match_saved_medicine
from .models import AuditLog, DoseEvent, FamilyContact, FamilyOutbox, Medicine, UserProfile
from .parser import parse_voice_utterance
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


def _format_food_hi(food: str) -> str:
    mapping = {
        "before breakfast": "nashte se pehle (khali pet)",
        "after breakfast": "nashte ke baad",
        "before meals": "khane se pehle",
        "after meals": "khane ke baad",
        "after dinner": "raat ke khane ke baad",
    }
    return mapping.get(food.lower(), food)


def _format_times_hi(times: list[str]) -> str:
    labels = []
    for t in times:
        try:
            hh, mm = [int(x) for x in t.split(":")[:2]]
        except ValueError:
            labels.append(t)
            continue
        if hh < 12:
            period = "subah"
            h12 = hh or 12
        elif hh < 17:
            period = "dopahar"
            h12 = hh - 12 if hh > 12 else 12
        elif hh < 20:
            period = "shaam"
            h12 = hh - 12
        else:
            period = "raat"
            h12 = hh - 12 if hh > 12 else 12
        min_part = f" {mm:02d}" if mm else ""
        labels.append(f"{period} {h12}{min_part} baje")
    return " aur ".join(labels)


def _reply_lang(profile: UserProfile, detected: str) -> str:
    if profile.preferred_language == "en":
        return "en"
    if profile.preferred_language == "hi":
        return "hi"
    return detected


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
    if payload.times is not None:
        med.times_json = json.dumps(payload.times)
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
    check_refill(db, med, get_effective_now(db))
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

    if payload.action == "taken":
        ev, days_left, low_stock = mark_dose_taken(
            db, event, now=now, words_heard=payload.words_heard, confidence=payload.confidence
        )
        return {
            "event": _to_dose_out(ev),
            "days_left": days_left,
            "low_stock": low_stock,
            "message_hi": "Bahut achha, note kar liya.",
            "message_en": "Well done, noted.",
        }
    if payload.action == "snooze":
        ev, max_reached = snooze_dose(
            db, event, now=now, words_heard=payload.words_heard, confidence=payload.confidence
        )
        return {
            "event": _to_dose_out(ev),
            "max_reached": max_reached,
            "message_hi": "Theek hai, 15 minute baad phir yaad dilaungi.",
            "message_en": "Okay, I will remind you again in 15 minutes.",
        }
    ev = skip_dose(db, event, now=now, words_heard=payload.words_heard, confidence=payload.confidence)
    return {
        "event": _to_dose_out(ev),
        "message_hi": "Skip note kar liya. Koi pareshani hai kya? Zaroorat ho toh doctor se poochhein.",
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
    return db.query(FamilyOutbox).order_by(FamilyOutbox.created_at.desc(), FamilyOutbox.id.desc()).all()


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


@router.post("/voice/process", response_model=VoiceResponseOut)
def process_voice(payload: VoiceInputIn, db: Session = Depends(get_db)):
    """Process a spoken transcript through deterministic safety rules, state machine, and optional Gemini NLU."""
    profile = _ensure_profile(db)
    override_now = datetime.fromisoformat(payload.now_iso).replace(tzinfo=None) if payload.now_iso else None
    now = get_effective_now(db, override_now)
    saved_meds = db.query(Medicine).filter(Medicine.active.is_(True)).all()
    saved_names = [m.name for m in saved_meds]

    active_event = None
    if payload.active_dose_event_id:
        active_event = db.query(DoseEvent).filter(DoseEvent.id == payload.active_dose_event_id).first()
    if active_event is None:
        # Check if any dose is currently due today
        today_str = now.date().isoformat()
        active_event = (
            db.query(DoseEvent)
            .filter(DoseEvent.dose_date == today_str, DoseEvent.status.in_(["due", "snoozed"]))
            .order_by(DoseEvent.scheduled_at.asc())
            .first()
        )

    parsed = parse_voice_utterance(
        transcript=payload.transcript,
        confidence=payload.confidence,
        saved_medicine_names=saved_names,
        has_active_reminder=active_event is not None,
        has_pending_setup=payload.pending_setup is not None,
        has_pending_disambiguation=payload.pending_disambiguation is not None,
    )
    lang = _reply_lang(profile, parsed.detected_user_lang)

    # 1. Noise / low confidence -> NEVER guess!
    if parsed.intent == "noise_unclear":
        msg = "Maaf kijiye, aawaz saaf nahi aayi. Kripya dobara bolein, ya neeche Le li ya Baad mein dabayein."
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
            reply_lang="hi",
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
            "Theek hai, ab main Hindi mein bolungi."
            if parsed.target_language == "hi"
            else "Okay, I will speak in English from now on."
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
            reply_lang=parsed.target_language,
            spoken_text=msg,
            updated_language=parsed.target_language,
        )

    # 3. Medical advice guardrail
    if parsed.intent == "medical_advice":
        msg = (
            "Only a doctor can tell you that. Should I message your son?"
            if lang == "en"
            else "Yeh sirf aapke doctor hi bata sakte hain. Kya main aapke bete ko message bhej doon?"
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
                    "Okay, I have sent a message to your son's outbox."
                    if lang == "en"
                    else "Theek hai, maine aapke bete ke liye message bhej diya hai."
                )
                return VoiceResponseOut(intent="family_messaged", reply_text=msg, reply_lang=lang, spoken_text=msg)
            if parsed.intent == "confirm_no":
                msg = "Okay, not sending a message." if lang == "en" else "Theek hai, message nahi bhej rahi hoon."
                return VoiceResponseOut(intent="cancelled", reply_text=msg, reply_lang=lang, spoken_text=msg)

        if dtype == "medicine_choice":
            if parsed.intent == "confirm_no":
                msg = "Okay, cancelled." if lang == "en" else "Theek hai, radd kar diya."
                return VoiceResponseOut(intent="cancelled", reply_text=msg, reply_lang=lang, spoken_text=msg)
            candidates = [m for m in saved_meds if m.name in pending_d.get("candidates", [])]
            chosen = None
            if len(candidates) == 1 and parsed.intent == "confirm_yes":
                chosen = candidates[0]
            else:
                m_res = match_saved_medicine(payload.transcript, candidates or saved_meds)
                if m_res.status == "matched":
                    chosen = m_res.medicine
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
                        else f"{chosen.name} mein {cnt} goli save kar li hain (lagbhag {days_left} din)."
                    )
                    if low_stock:
                        msg += (
                            " Stock is below 5 days, so I reminded your family."
                            if lang == "en"
                            else " Yeh 5 din se kam hai, isliye bete ko refill message bhej diya hai."
                        )
                    return VoiceResponseOut(intent="refill_stock", reply_text=msg, reply_lang=lang, spoken_text=msg)
                # Execute dose action on chosen medicine
                return _execute_dose_action_for_medicine(
                    db, chosen, action, now, payload.transcript, payload.confidence, lang
                )

    # 5. Pending medicine setup confirmation (Step 1: nothing saved without clear yes!)
    if payload.pending_setup:
        draft = dict(payload.pending_setup)
        if parsed.intent == "confirm_yes":
            med = Medicine(
                name=draft["name"],
                strength=draft.get("strength", ""),
                dose=int(draft.get("dose", 1)),
                dose_unit=draft.get("dose_unit", "tablet"),
                times_json=json.dumps(draft.get("times", ["08:00"])),
                food_instruction=draft.get("food_instruction", "after breakfast"),
                stock_count=int(draft.get("stock_count", 15)),
                photo=draft.get("photo"),
                aliases=draft.get("aliases", ""),
                active=True,
            )
            db.add(med)
            db.flush()
            check_refill(db, med, now)
            db.add(
                AuditLog(
                    event_type="medicine_added",
                    medicine_name=med.name,
                    status="saved",
                    words_heard=payload.transcript,
                    reply_text=f"Confirmed & saved {med.name} {med.strength}",
                    created_at=now,
                )
            )
            db.commit()
            ensure_daily_schedule(db, target_date=now.date(), now=now)
            msg = (
                f"Saved {med.name} {med.strength}, {med.dose} {med.dose_unit} at {', '.join(parse_times(med.times_json))}."
                if lang == "en"
                else f"Bahut achha, {med.name} {med.strength} save ho gayi hai."
            )
            return VoiceResponseOut(intent="medicine_saved", reply_text=msg, reply_lang=lang, spoken_text=msg)

        if parsed.intent == "confirm_no":
            msg = (
                "Okay, not saved. Please tell me the medicine name, dose, and time again."
                if lang == "en"
                else "Theek hai, save nahi kiya. Kripya dawai ka naam, matra aur samay dobara bolein."
            )
            return VoiceResponseOut(intent="setup_cancelled", reply_text=msg, reply_lang=lang, spoken_text=msg)

        # If user spoke corrections instead of yes/no, keep waiting for clear yes
        times_str = _format_times_hi(draft.get("times", ["08:00"]))
        msg = (
            f"Please say Haan to save {draft['name']} {draft.get('strength','')}, {draft.get('dose',1)} goli, {times_str}, ya Nahi to cancel."
        )
        return VoiceResponseOut(
            intent="setup_confirm_pending",
            reply_text=msg,
            reply_lang="hi",
            spoken_text=msg,
            needs_confirmation=True,
            ask_strip_photo=True,
            pending_setup=draft,
        )

    # 6. Questions (Step 4)
    if parsed.intent == "query_today_due":
        ans = answer_today_due(db, now, lang)
        db.add(AuditLog(event_type="voice_query", status="query_today_due", words_heard=payload.transcript, reply_text=ans, created_at=now))
        db.commit()
        return VoiceResponseOut(intent="query_today_due", reply_text=ans, reply_lang=lang, spoken_text=ans)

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
        m_res = match_saved_medicine(parsed.medicine_query, saved_meds)
        if m_res.status == "not_found":
            if len(saved_meds) == 1:
                m_res.status = "matched"
                m_res.medicine = saved_meds[0]
            else:
                names = ", ".join(m.name for m in saved_meds)
                msg = (
                    f"Which medicine has {parsed.stock_count} tablets left? Your saved medicines are: {names}."
                    if lang == "en"
                    else f"Kis dawai mein {parsed.stock_count} goli bachi hain? Aapki dawaiyan hain: {names}."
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
        if m_res.status == "ambiguous":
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
            else f"{med.name} mein {parsed.stock_count} goli note kar li hain, lagbhag {days_left} din chalegi."
        )
        if low_stock:
            msg += (
                " That is below 5 days, so I created a refill reminder for your family."
                if lang == "en"
                else " Yeh 5 din se kam hai, isliye parivar ko refill reminder bhej diya hai."
            )
        return VoiceResponseOut(intent="refill_stock", reply_text=msg, reply_lang=lang, spoken_text=msg)

    # 8. Dose confirmation (taken / snooze / skip)
    if parsed.intent in ("dose_taken", "dose_snooze", "dose_skip"):
        # Check if user explicitly named a medicine in their sentence
        m_res = match_saved_medicine(parsed.medicine_query, saved_meds)
        if m_res.status == "ambiguous":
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
        # If no medicine named explicitly, act on active reminder if present
        if active_event is not None:
            return _execute_dose_action_on_event(
                db, active_event, parsed.intent, now, payload.transcript, payload.confidence, lang
            )
        msg = (
            "I could not find that medicine on your saved list. Which medicine do you mean?"
            if lang == "en"
            else "Yeh dawai aapki saved list mein nahi mili. Kripya dawai ka sahi naam bolein."
        )
        return VoiceResponseOut(intent="medicine_not_found", reply_text=msg, reply_lang=lang, spoken_text=msg)

    # 9. Setup new medicine (Step 1) -> never infer missing regimen details.
    if parsed.intent == "setup_incomplete":
        missing = parsed.missing_setup_fields
        if parsed.medicine_query:
            msg = (
                f"I heard {parsed.medicine_query}, but still need its {', '.join(missing)}. "
                "Please repeat the medicine name, strength, number of tablets per dose, exact time, "
                "and whether to take it before or after food. Nothing has been saved."
                if lang == "en"
                else f"Maine {parsed.medicine_query} suna, lekin {', '.join(missing)} ki jaankari chahiye. "
                "Dawai ka naam, strength, har baar kitni goli, exact samay aur khane se pehle ya baad batayein. "
                "Abhi kuch save nahi hua hai."
            )
        else:
            msg = (
                "I could not verify every medicine detail from the transcript. Please clearly say the name, "
                "strength, dose, exact time, and food instruction. Nothing has been saved."
                if lang == "en"
                else "Dawai ki sabhi jaankari saaf nahi mili. Naam, strength, dose, exact samay aur khane ka nirdesh batayein. "
                "Abhi kuch save nahi hua hai."
            )
        return VoiceResponseOut(
            intent="setup_incomplete",
            reply_text=msg,
            reply_lang=lang,
            spoken_text=msg,
            extra={"missing_fields": missing},
        )

    # 10. Complete setup requires a clear yes and requests a strip photo.
    if parsed.intent == "setup_medicine" and parsed.medicine_query:
        draft = {
            "name": parsed.medicine_query,
            "strength": parsed.strength,
            "dose": parsed.dose,
            "dose_unit": "tablet",
            "times": parsed.times or ["08:00"],
            "food_instruction": parsed.food_instruction or "after breakfast",
            "stock_count": 15,
        }
        times_hi = _format_times_hi(draft["times"])
        food_hi = _format_food_hi(draft["food_instruction"])
        strength_part = f" {draft['strength']}" if draft["strength"] else ""
        if lang == "en":
            msg = (
                f"I heard: {draft['dose']} tablet {draft['name']}{strength_part}, daily at {', '.join(draft['times'])}, "
                f"{draft['food_instruction']}. Please show the strip to the camera to confirm spelling. "
                "Is this correct? Say Yes to save or No to cancel."
            )
        else:
            msg = (
                f"Maine suna: {draft['dose']} goli {draft['name']}{strength_part}, roz {times_hi}, {food_hi}. "
                "Spelling pakki karne ke liye patta camera ko dikhayein. Kya yeh sahi hai? Haan ya Nahi bolein."
            )
        return VoiceResponseOut(
            intent="setup_medicine",
            reply_text=msg,
            reply_lang=lang,
            spoken_text=msg,
            needs_confirmation=True,
            ask_strip_photo=True,
            pending_setup=draft,
        )

    # Fallback: never guess when unclear
    msg = (
        "Sorry, I did not understand clearly. Please repeat, or tap Le li or Baad mein below."
        if lang == "en"
        else "Maaf kijiye, main samajh nahi paayi. Kripya dobara bolein, ya neeche button dabayein."
    )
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
    event = (
        db.query(DoseEvent)
        .filter(
            DoseEvent.medicine_id == medicine.id,
            DoseEvent.dose_date == today_str,
            DoseEvent.status.in_(["due", "snoozed", "pending"]),
        )
        .order_by(DoseEvent.scheduled_at.asc())
        .first()
    )
    if event is None:
        msg = (
            f"{medicine.name} has no pending dose right now."
            if lang == "en"
            else f"{medicine.name} ki aaj ki dawai pehle hi note ho chuki hai."
        )
        return VoiceResponseOut(intent="already_done", reply_text=msg, reply_lang=lang, spoken_text=msg)
    return _execute_dose_action_on_event(db, event, action, now, transcript, confidence, lang)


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
        msg = (
            f"Well done, {ev.medicine_name} noted."
            if lang == "en"
            else f"Bahut achha, {ev.medicine_name} note kar liya."
        )
        if low_stock:
            msg += (
                f" Only {days_left} days left, family notified for refill."
                if lang == "en"
                else f" Sirf {days_left} din ki goli bachi hai, parivar ko refill ke liye bata diya hai."
            )
        return VoiceResponseOut(
            intent="dose_taken",
            reply_text=msg,
            reply_lang=lang,
            spoken_text=msg,
            active_dose_event=_to_dose_out(ev),
        )
    if action == "dose_snooze":
        ev, _ = snooze_dose(db, event, now=now, words_heard=transcript, confidence=confidence)
        msg = (
            "Okay, I will remind you again in 15 minutes."
            if lang == "en"
            else "Theek hai, 15 minute baad phir yaad dilaungi."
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
        f"Recorded {ev.medicine_name} as skipped. Is there any problem? Should I message your son?"
        if lang == "en"
        else f"{ev.medicine_name} skip note kar liya. Kya koi pareshani hai? Kya main aapke bete ko message bhejun?"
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
