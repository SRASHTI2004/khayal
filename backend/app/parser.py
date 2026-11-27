"""Rule-based Hinglish/Hindi/English voice parser + optional Gemini messy-sentence NLU."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from .config import get_settings

WORD_NUMBERS = {
    "ek": 1,
    "one": 1,
    "do": 2,
    "two": 2,
    "teen": 3,
    "three": 3,
    "chaar": 4,
    "char": 4,
    "four": 4,
    "paanch": 5,
    "panch": 5,
    "five": 5,
    "chhe": 6,
    "six": 6,
    "saat": 7,
    "seven": 7,
    "aath": 8,
    "eight": 8,
    "nau": 9,
    "nine": 9,
    "das": 10,
    "ten": 10,
    "gyarah": 11,
    "barah": 12,
    "pandrah": 15,
    "bees": 20,
    "twenty": 20,
    "pachchees": 25,
    "twenty five": 25,
    "tees": 30,
    "thirty": 30,
    "chalis": 40,
    "forty": 40,
    "pachas": 50,
    "fifty": 50,
    "saath": 60,
    "sixty": 60,
    "pachattar": 75,
    "seventy five": 75,
    "sau": 100,
    "hundred": 100,
    "five hundred": 500,
    "paanch sau": 500,
}

TIME_WORD_HOURS = {
    "ek": 1,
    "one": 1,
    "do": 2,
    "two": 2,
    "teen": 3,
    "three": 3,
    "chaar": 4,
    "four": 4,
    "paanch": 5,
    "five": 5,
    "chhe": 6,
    "six": 6,
    "saat": 7,
    "seven": 7,
    "aath": 8,
    "eight": 8,
    "nau": 9,
    "nine": 9,
    "das": 10,
    "ten": 10,
    "gyarah": 11,
    "eleven": 11,
    "barah": 12,
    "twelve": 12,
}


@dataclass
class ParsedVoiceIntent:
    """Structured interpretation of a spoken user utterance."""

    intent: str
    # Possible intents:
    # noise_unclear, set_language, medical_advice, confirm_yes, confirm_no,
    # dose_taken, dose_snooze, dose_skip,
    # query_today_due, query_finishing_soon, query_last_night,
    # refill_stock, setup_medicine, unknown
    medicine_query: str = ""
    strength: str = ""
    dose: int = 1
    times: list[str] = field(default_factory=list)
    food_instruction: str = "after breakfast"
    stock_count: int | None = None
    target_language: str | None = None
    detected_user_lang: str = "hi"
    used_gemini: bool = False
    missing_setup_fields: list[str] = field(default_factory=list)


def detect_utterance_language(text: str) -> str:
    """Heuristically detect whether user mostly spoke English, Hindi, or Hinglish."""
    low = text.lower()
    if any("\u0900" <= ch <= "\u097f" for ch in text):
        return "hi"
    hindi_markers = {
        "subah", "shaam", "raat", "dopahar", "nashte", "khane", "pehle", "baad",
        "goli", "dawai", "patte", "patta", "bachi", "hain", "hai", "le li", "kha li",
        "nahi", "haan", "baad mein", "aaj", "kal", "kaun", "khatam", "roz", "boliye",
        "band", "kya", "mere", "wali", "mein", "baje",
    }
    english_markers = {
        "morning", "evening", "night", "before", "after", "breakfast", "dinner",
        "tablet", "tablets", "medicine", "medicines", "taken", "took", "skip",
        "later", "snooze", "due", "today", "finishing", "soon", "last night",
        "strip", "left", "should", "stop", "speak", "english", "daily",
    }
    hi_hits = sum(1 for m in hindi_markers if m in low)
    en_hits = sum(1 for m in english_markers if m in low)
    if en_hits > hi_hits and hi_hits == 0:
        return "en"
    return "hi"


def _replace_number_words(text: str) -> str:
    result = text.lower()
    # Replace multi-word numbers first
    for phrase in sorted(WORD_NUMBERS.keys(), key=len, reverse=True):
        val = WORD_NUMBERS[phrase]
        result = re.sub(rf"\b{re.escape(phrase)}\b", str(val), result)
    return result


def _extract_times_and_food(low: str) -> tuple[list[str], str]:
    times: list[str] = []
    food = "after breakfast"

    # Food instructions
    if any(k in low for k in ["khali pet", "empty stomach", "nashte se pehle", "before breakfast"]):
        food = "before breakfast"
    elif any(k in low for k in ["khane se pehle", "before meal", "before food", "before dinner", "before lunch"]):
        food = "before meals"
    elif any(k in low for k in ["nashte ke baad", "after breakfast", "nashta ke baad"]):
        food = "after breakfast"
    elif any(k in low for k in ["sone se pehle", "bedtime", "raat ko khane ke baad", "after dinner"]):
        food = "after dinner"
    elif any(k in low for k in ["khane ke baad", "after meals", "after food", "dono time"]):
        food = "after meals"

    # Explicit HH:MM or "9 baje" / "9 pm"
    replaced = _replace_number_words(low)
    explicit_matches = re.findall(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm|baje)?\b", replaced)
    for hh_s, mm_s, period in explicit_matches:
        hh = int(hh_s)
        mm = int(mm_s) if mm_s else 0
        if period in ("am", "pm", "baje") or mm_s:
            if hh > 23 or mm > 59:
                continue
            if period == "pm" and hh < 12:
                hh += 12
            elif period == "baje" and any(k in low for k in ["raat", "shaam", "night", "evening"]) and hh < 12:
                hh += 12
            t_str = f"{hh:02d}:{mm:02d}"
            if t_str not in times:
                times.append(t_str)

    if not times:
        if any(k in low for k in ["twice", "do baar", "two times", "subah shaam", "subah aur raat", "morning and night"]):
            times = ["08:30", "20:30"]
            if food == "after breakfast":
                food = "after meals"
        else:
            if any(k in low for k in ["subah", "morning", "nashte", "nashta", "breakfast"]):
                times.append("07:00" if food == "before breakfast" else "08:00")
            if any(k in low for k in ["dopahar", "afternoon", "lunch"]):
                times.append("13:30")
            if any(k in low for k in ["shaam", "evening"]):
                times.append("18:30")
            if any(k in low for k in ["raat", "night", "dinner", "sone"]):
                times.append("21:30")
                if food == "after breakfast":
                    food = "after dinner"

    if not times:
        times = ["08:00"]
    return times, food


def _extract_setup_fields(transcript: str) -> tuple[str, str, int, list[str], str]:
    low = transcript.lower().strip()
    replaced = _replace_number_words(low)
    times, food = _extract_times_and_food(low)

    # Dose extraction: e.g., "2 goli", "2 tablets"
    dose = 1
    dose_match = re.search(r"\b(\d+)\s*(?:goli|goliya|goliyan|tablet|tablets|pill|pills)\b", replaced)
    if dose_match:
        dose = max(1, min(6, int(dose_match.group(1))))

    # Strength extraction: first number not immediately followed by goli/tablet/baje
    strength = ""
    for m in re.finditer(r"\b(\d+(?:\.\d+)?)\s*(mg|mcg|ml|g)?\b", replaced):
        num_val = m.group(1)
        unit = m.group(2) or ""
        after = replaced[m.end():m.end() + 14].strip()
        if after.startswith(("goli", "tablet", "pill", "baje", "am", "pm")):
            continue
        if ":" in replaced[max(0, m.start() - 1):m.end() + 2]:
            continue
        strength = f"{num_val}{(' ' + unit) if unit else ''}".strip()
        break

    # Extract medicine name: words before first number or schedule keyword
    stop_markers = {
        "subah", "shaam", "raat", "dopahar", "morning", "evening", "night",
        "nashte", "nashta", "khane", "khali", "before", "after", "roz", "daily",
        "twice", "goli", "tablet", "tablets", "once", "baje", "ke", "se", "aur",
    }
    raw_words = re.findall(r"[a-zA-Z0-9]+", transcript)
    name_parts: list[str] = []
    for w in raw_words:
        wl = w.lower()
        if wl in stop_markers or wl in WORD_NUMBERS or wl.isdigit() or wl in {"mg", "mcg", "ml"}:
            if name_parts:
                break
            continue
        name_parts.append(w)
        if len(name_parts) >= 2:
            break

    med_name = " ".join(name_parts).strip().title()
    return med_name, strength, dose, times, food


def parse_with_rules(
    transcript: str,
    confidence: float | None = None,
    has_active_reminder: bool = False,
    has_pending_setup: bool = False,
    has_pending_disambiguation: bool = False,
) -> ParsedVoiceIntent:
    """Deterministic rule-based parser that works completely offline with no API key."""
    text = (transcript or "").strip()
    if not text or (confidence is not None and confidence < 0.55):
        return ParsedVoiceIntent(intent="noise_unclear", detected_user_lang="hi")

    low = text.lower()
    user_lang = detect_utterance_language(text)

    # 1. Language switch command
    if any(p in low for p in ["hindi mein boliye", "hindi me boliye", "hindi mein bolo", "speak in hindi", "hindi only"]):
        return ParsedVoiceIntent(intent="set_language", target_language="hi", detected_user_lang="hi")
    if any(p in low for p in ["english mein boliye", "speak in english", "angrezi mein", "in english please"]):
        return ParsedVoiceIntent(intent="set_language", target_language="en", detected_user_lang="en")

    # 2. Medical advice guardrail (check BEFORE skip/other commands so "should I stop" is caught safely)
    medical_patterns = [
        r"\bshould i stop\b",
        r"\bcan i stop\b",
        r"\bstop (?:this|my|the) (?:tablet|medicine|pill)\b",
        r"\bband kar (?:doon|du|de|sakta|sakti)\b",
        r"\bchhod (?:doon|du)\b",
        r"\bdose (?:badha|kam|change|increase|reduce)\b",
        r"\bside effect\b",
        r"\bchakkar\b",
        r"\bheadache\b",
        r"\bsar dard\b",
        r"\bbukhar\b",
        r"\bfever\b",
        r"\bwhat medicine should i take\b",
        r"\bkaun si (?:dawai|goli) loon\b",
    ]
    if any(re.search(pat, low) for pat in medical_patterns):
        return ParsedVoiceIntent(intent="medical_advice", detected_user_lang=user_lang)

    # 3. Confirmation yes / no when waiting on setup or disambiguation
    yes_words = {"haan", "han", "yes", "ha", "sahi", "theek", "ok", "okay", "save", "ji", "ji haan", "bhej do", "bhejo"}
    no_words = {"nahi", "no", "na", "galat", "cancel", "mat", "mat bhejo"}
    clean_words = set(re.findall(r"[a-z]+", low))
    if has_pending_setup or has_pending_disambiguation:
        if clean_words & yes_words and not (clean_words & {"le", "li", "leni"}):
            return ParsedVoiceIntent(intent="confirm_yes", medicine_query=text, detected_user_lang=user_lang)
        if clean_words & no_words and not (clean_words & {"nahi leni"}):
            return ParsedVoiceIntent(intent="confirm_no", medicine_query=text, detected_user_lang=user_lang)

    # 4. Questions (Step 4)
    if any(p in low for p in ["due today", "baaki hai", "kaun si dawai", "aaj kaun", "which medicines are due", "what medicines are due", "aaj ki dawai"]):
        return ParsedVoiceIntent(intent="query_today_due", detected_user_lang=user_lang)
    if any(p in low for p in ["finishing soon", "khatam hone", "khatam ho", "running low", "which tablet is finishing", "kaun si goli khatam"]):
        return ParsedVoiceIntent(intent="query_finishing_soon", detected_user_lang=user_lang)
    if any(p in low for p in ["last night", "kal raat"]):
        return ParsedVoiceIntent(intent="query_last_night", detected_user_lang=user_lang)

    # 5. Refill stock update (Step 5): "a strip has 10 tablets left", "patte mein 10 goli bachi"
    if any(p in low for p in ["left", "bachi", "bacha", "strip has", "patte mein", "patta mein", "stock"]):
        replaced = _replace_number_words(low)
        nums = re.findall(r"\b(\d+)\b", replaced)
        if nums:
            # Prefer a number followed by tablet/goli/left/bachi
            count_match = re.search(r"\b(\d+)\s*(?:tablet|tablets|goli|goliya|goliyan|left|bachi)\b", replaced)
            count = int(count_match.group(1)) if count_match else int(nums[-1])
            return ParsedVoiceIntent(
                intent="refill_stock",
                medicine_query=text,
                stock_count=count,
                detected_user_lang=user_lang,
            )

    # 6. Dose reminder responses (Step 2)
    if any(p in low for p in ["nahi leni", "nahi lena", "skip", "mat do", "don't want", "not taking"]):
        return ParsedVoiceIntent(intent="dose_skip", medicine_query=text, detected_user_lang=user_lang)
    if any(p in low for p in ["baad mein", "baad me", "thodi der", "snooze", "later", "remind later", "15 minute"]):
        return ParsedVoiceIntent(intent="dose_snooze", medicine_query=text, detected_user_lang=user_lang)
    if any(p in low for p in ["le li", "leli", "kha li", "khali", "le liya", "taken", "took", "done", "had my"]):
        return ParsedVoiceIntent(intent="dose_taken", medicine_query=text, detected_user_lang=user_lang)

    if has_active_reminder and clean_words & yes_words:
        return ParsedVoiceIntent(intent="dose_taken", medicine_query=text, detected_user_lang=user_lang)

    # 7. Setup new medicine (Step 1): contains schedule/frequency/food/strength cues
    setup_cues = [
        "roz", "daily", "subah", "shaam", "raat", "morning", "evening", "night",
        "nashte", "khane", "breakfast", "dinner", "after", "before", "twice", "once", "baje", "mg",
    ]
    if sum(1 for c in setup_cues if c in low) >= 1 and not any(q in low for q in ["?", "kaun", "what", "which", "whether"]):
        med_name, strength, dose, times, food = _extract_setup_fields(text)
        if med_name:
            explicit_food = any(
                cue in low
                for cue in (
                    "khali pet", "empty stomach", "nashte se pehle", "before breakfast",
                    "khane se pehle", "before meal", "before food", "before dinner", "before lunch",
                    "nashte ke baad", "after breakfast", "nashta ke baad", "sone se pehle",
                    "bedtime", "raat ko khane ke baad", "after dinner", "khane ke baad",
                    "after meals", "after food",
                )
            )
            replaced = _replace_number_words(low)
            explicit_time = bool(
                re.search(r"\b\d{1,2}:\d{2}\b", replaced)
                or re.search(r"\b(?:\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|ek|do|teen|chaar|paanch|chhe|saat|aath|nau|das|gyarah|barah)\s*(?:am|pm|baje)\b", replaced)
            )
            explicit_dose = bool(
                re.search(r"\b(?:\d+|one|two|three|four|five|six|ek|do|teen|chaar|paanch|chhe|saat)\s*(?:goli|goliya|goliyan|tablet|tablets|pill|pills)\b", replaced)
            )
            missing = []
            if not strength:
                missing.append("strength")
            if not explicit_dose:
                missing.append("dose")
            if not explicit_time:
                missing.append("exact time")
            if not explicit_food:
                missing.append("food instruction")
            if missing:
                return ParsedVoiceIntent(
                    intent="setup_incomplete",
                    medicine_query=med_name,
                    missing_setup_fields=missing,
                    detected_user_lang=user_lang,
                )
            return ParsedVoiceIntent(
                intent="setup_medicine",
                medicine_query=med_name,
                strength=strength,
                dose=dose,
                times=times,
                food_instruction=food,
                detected_user_lang=user_lang,
            )

    return ParsedVoiceIntent(intent="unknown", medicine_query=text, detected_user_lang=user_lang)


def parse_with_gemini_if_available(
    transcript: str,
    saved_medicine_names: list[str],
    has_active_reminder: bool = False,
) -> ParsedVoiceIntent | None:
    """
    Use Gemini ONLY to understand messy spoken sentences when GEMINI_API_KEY is set.
    Returns None if no key is configured or if the call fails, so caller falls back to rules.
    """
    settings = get_settings()
    if not settings.ai_enabled:
        return None

    try:
        from google import genai  # type: ignore

        client = genai.Client(api_key=settings.gemini_api_key)
        prompt = (
            "You parse messy Hindi/Hinglish/Indian-English voice transcripts for a senior citizen's medicine app.\n"
            f"User's saved medicines: {saved_medicine_names}\n"
            f"Active reminder currently open: {has_active_reminder}\n"
            f'Transcript: "{transcript}"\n\n'
            "Return ONLY valid JSON with keys:\n"
            '- "intent": one of ["set_language","medical_advice","dose_taken","dose_snooze","dose_skip",'
            '"query_today_due","query_finishing_soon","query_last_night","refill_stock","setup_medicine","unknown"]\n'
            '- "medicine_query": string (medicine name or hint spoken, empty if none)\n'
            '- "strength": string (e.g. "40", "500")\n'
            '- "dose": integer (tablets per intake, default 1)\n'
            '- "times": array of "HH:MM" strings (e.g. ["08:00"] or ["08:30","20:30"])\n'
            '- "food_instruction": string (e.g. "after breakfast", "before breakfast", "after meals", "after dinner")\n'
            '- "stock_count": integer or null\n'
            '- "target_language": "hi" or "en" or null\n'
            '- "detected_user_lang": "hi" or "en"\n'
        )
        resp = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        raw = (resp.text or "").strip()
        raw = re.sub(r"^```json\s*|\s*```$", "", raw, flags=re.IGNORECASE).strip()
        data: dict[str, Any] = json.loads(raw)
        return ParsedVoiceIntent(
            intent=str(data.get("intent", "unknown")),
            medicine_query=str(data.get("medicine_query") or transcript),
            strength=str(data.get("strength") or ""),
            dose=max(1, int(data.get("dose") or 1)),
            times=[str(t) for t in (data.get("times") or ["08:00"])],
            food_instruction=str(data.get("food_instruction") or "after breakfast"),
            stock_count=int(data["stock_count"]) if data.get("stock_count") is not None else None,
            target_language=data.get("target_language"),
            detected_user_lang=str(data.get("detected_user_lang") or detect_utterance_language(transcript)),
            used_gemini=True,
        )
    except Exception:
        return None


def parse_voice_utterance(
    transcript: str,
    confidence: float | None,
    saved_medicine_names: list[str],
    has_active_reminder: bool = False,
    has_pending_setup: bool = False,
    has_pending_disambiguation: bool = False,
) -> ParsedVoiceIntent:
    """
    Parse spoken transcript using deterministic rules first;
    use Gemini only for messy sentences if GEMINI_API_KEY is configured and rules returned unknown.
    """
    rule_res = parse_with_rules(
        transcript=transcript,
        confidence=confidence,
        has_active_reminder=has_active_reminder,
        has_pending_setup=has_pending_setup,
        has_pending_disambiguation=has_pending_disambiguation,
    )
    if rule_res.intent != "unknown":
        return rule_res

    gemini_res = parse_with_gemini_if_available(
        transcript=transcript,
        saved_medicine_names=saved_medicine_names,
        has_active_reminder=has_active_reminder,
    )
    if gemini_res is not None and gemini_res.intent == "setup_medicine":
        # Gemini may normalize phrasing, but it must not supply regimen values
        # that were absent from the user's own words.
        return ParsedVoiceIntent(
            intent="setup_incomplete",
            medicine_query="",
            missing_setup_fields=["name", "strength", "dose", "exact time", "food instruction"],
            detected_user_lang=rule_res.detected_user_lang,
        )
    if gemini_res is not None and gemini_res.intent != "unknown":
        return gemini_res

    return rule_res
