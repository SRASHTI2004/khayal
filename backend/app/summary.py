"""Plain-code weekly summary counts and voice Q&A query helpers."""

from __future__ import annotations

from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from .inventory import medicine_stock_status, parse_times
from .models import DoseEvent, Medicine
from .spoken import spoken_number, spoken_time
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
        spoken_times_hi=[spoken_time(t, "hi") for t in times],
        spoken_times_en=[spoken_time(t, "en") for t in times],
        food_instruction=med.food_instruction,
        stock_count=med.stock_count,
        days_left=days_left,
        low_stock=low_stock,
        photo=med.photo,
        aliases=med.aliases,
        active=med.active,
        created_at=med.created_at,
    )


def _weekly_speech(
    taken: int, on_time: int, missed: int, skipped: int, pending: int, awaiting: int, refill_names: list[str],
) -> tuple[str, str, str]:
    def en_doses(count: int) -> str:
        return f"{spoken_number(count, 'en')} {'dose' if count == 1 else 'doses'}"

    def hi_doses(count: int) -> str:
        return f"{spoken_number(count, 'hi')} {'खुराक' if count == 1 else 'खुराकें'}"

    if not taken:
        en = ["We have no confirmed doses this week."]
        hi = ["इस हफ़्ते अभी किसी खुराक के लेने की पुष्टि नहीं हुई है।"]
    elif taken == on_time:
        en = [f"This week, you took {en_doses(taken)} on time."]
        hi = [f"इस हफ़्ते आपने {hi_doses(taken)} समय पर ली{'ं' if taken != 1 else ''}।"]
    else:
        en = [f"This week, you took {en_doses(taken)}. Of those, {en_doses(on_time)} {'was' if on_time == 1 else 'were'} on time."
              if on_time else f"This week, you took {en_doses(taken)}. All were recorded late."]
        if on_time:
            hi = [f"इस हफ़्ते {hi_doses(taken)} ली गईं। उनमें से {hi_doses(on_time)} समय पर ली {'गई' if on_time == 1 else 'गईं'}।"]
        else:
            hi = [f"इस हफ़्ते {hi_doses(taken)} देर से ली {'गई' if taken == 1 else 'गईं'}।"]

    if not missed and not skipped:
        en.append("No doses were missed or skipped.")
        hi.append("कोई खुराक छूटी नहीं और कोई खुराक छोड़ी नहीं गई।")
    if missed:
        en.append(f"You missed {en_doses(missed)}.")
        hi.append(f"{hi_doses(missed)} छूट {'गई' if missed == 1 else 'गईं'}।")
    if skipped:
        en.append(f"You skipped {en_doses(skipped)}.")
        hi.append(f"{hi_doses(skipped)} छोड़ी {'गई' if skipped == 1 else 'गईं'}।")
    if awaiting:
        en.append(f"{en_doses(awaiting).capitalize()} still need confirmation." if awaiting != 1
                  else "One dose still needs confirmation.")
        hi.append(f"{hi_doses(awaiting)} के लेने की पुष्टि अभी बाकी है।")
    if pending:
        en.append(f"{en_doses(pending).capitalize()} {'is' if pending == 1 else 'are'} still scheduled.")
        hi.append(f"{hi_doses(pending)} अभी बाकी {'है' if pending == 1 else 'हैं'}।")
    else:
        en.append("There are no upcoming doses in this report.")
        hi.append("इस सारांश में आगे कोई खुराक तय नहीं है।")
    if refill_names:
        en.append(f"Running low on {', '.join(refill_names)}.")
        hi.append(f"इन दवाओं की आपूर्ति कम है: {', '.join(refill_names)}।")
    else:
        en.append("No medicine needs a refill right now.")
        hi.append("फिलहाल कोई दवा मँगवाने की ज़रूरत नहीं है।")

    hinglish_refill = (f"{', '.join(refill_names)} का स्टॉक कम है।"
                        if refill_names else "अभी किसी दवा का रिफ़िल नहीं चाहिए।")
    return " ".join(en), " ".join(hi), "इस हफ़्ते की दवाओं का अपडेट। " + " ".join([*hi[:-1], hinglish_refill])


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
    refill_names_hi = ", ".join(m.name for m in refill_meds) or "कोई नहीं"
    summary_hi = (
        f"इस सप्ताह {spoken_number(elapsed_count, 'hi')} में से {spoken_number(taken_on_time, 'hi')} खुराकें समय पर ली गईं। "
        f"{spoken_number(missed_count, 'hi')} छूट गईं। {spoken_number(pending_count, 'hi')} बाकी हैं। कम दवा बची है: {refill_names_hi}।"
    )

    spoken_en, spoken_hi, spoken_hinglish = _weekly_speech(
        taken_total, taken_on_time, missed_count, skipped_count, pending_count,
        sum(e.status in ("due", "snoozed") for e in elapsed), [m.name for m in refill_meds],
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
        spoken_summary_en=spoken_en,
        spoken_summary_hi=spoken_hi,
        spoken_summary_hinglish=spoken_hinglish,
    )


def answer_today_due(db: Session, now: datetime, lang: str = "hi", *, remaining: bool = True) -> str:
    events = db.query(DoseEvent).filter(DoseEvent.dose_date == now.date().isoformat())
    if remaining:
        events = events.filter(DoseEvent.status.in_(["pending", "due", "snoozed"]))
    doses = events.order_by(DoseEvent.scheduled_at).all()
    if not doses:
        if remaining:
            return "There are no remaining doses today." if lang == "en" else "आज कोई खुराक बाकी नहीं है।"
        return "There are no doses scheduled today." if lang == "en" else "आज कोई खुराक तय नहीं है।"

    phrases = [
        f"{event.medicine_name}, {spoken_time(event.scheduled_time, lang)}"
        for event in doses
    ]
    header = (
        "Remaining today" if remaining else "Today's schedule"
    ) if lang == "en" else ("आज की बाकी खुराकें" if remaining else "आज की दवाओं का समय")
    return f"{header}. " + "; ".join(phrases) + "." if lang == "en" else f"{header}। " + "। ".join(phrases) + "।"


def answer_finishing_soon(db: Session, lang: str = "hi") -> str:
    """Answer 'Which tablet is finishing soon?' in 1-2 short sentences."""
    meds = db.query(Medicine).filter(Medicine.active.is_(True)).all()
    med_outs = sorted((to_medicine_out(m) for m in meds), key=lambda m: m.days_left)
    low = [m for m in med_outs if m.low_stock]
    if low:
        top = low[0]
        if lang == "en":
            return f"{top.name} is finishing soon with {top.stock_count} tablets left (~{top.days_left} days)."
        return f"{top.name} की {spoken_number(top.stock_count, lang)} गोली बची हैं। लगभग {spoken_number(top.days_left, lang)} दिन की दवा बाकी है।"
    if med_outs:
        top = med_outs[0]
        if lang == "en":
            return f"All tablets are stocked for at least 5 days. {top.name} has {top.stock_count} tablets left."
        return f"सभी दवाएँ कम से कम पाँच दिन की हैं। {top.name} की {spoken_number(top.stock_count, lang)} गोली बची हैं।"
    return (
        "No medicines are saved yet."
        if lang == "en"
        else "अभी कोई दवा दर्ज नहीं है।"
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
            else "पिछली रात की कोई खुराक दर्ज नहीं है।"
        )
    taken = [e.medicine_name for e in night_events if e.status == "taken"]
    not_taken = [e.medicine_name for e in night_events if e.status != "taken"]
    if not not_taken:
        names = ", ".join(taken)
        return (
            f"Yes, last night's {names} was taken."
            if lang == "en"
            else f"हाँ। पिछली रात {names} की खुराक ली गई थी।"
        )
    if taken:
        return (
            f"Last night {', '.join(taken)} was taken, but {', '.join(not_taken)} was not confirmed."
            if lang == "en"
            else f"पिछली रात {', '.join(taken)} ली गई। {', '.join(not_taken)} की पुष्टि नहीं हुई।"
        )
    return (
        f"Last night's {', '.join(not_taken)} was not confirmed."
        if lang == "en"
        else f"पिछली रात {', '.join(not_taken)} की पुष्टि नहीं हुई।"
    )
