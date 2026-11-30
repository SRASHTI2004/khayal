"""Rule-based Hinglish/Hindi/English voice parser + optional Gemini messy-sentence NLU."""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

from .config import get_settings

WORD_NUMBERS = {
    "ek": 1,
    "one": 1,
    "do": 2,
    "two": 2,
    "eleven": 11,
    "twelve": 12,
    "fifteen": 15,
    "forty five": 45,
    "five sau": 500,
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

DOSE_REPLIES = {
    "dose_taken": {"le li", "leli", "kha li", "khali", "le liya", "taken", "took", "done", "had my", "ले ली", "खा ली", "ले लिया"},
    "dose_snooze": {"baad mein", "baad me", "thodi der", "snooze", "later", "remind later", "15 minute", "बाद में"},
    "dose_skip": {"nahi leni", "nahi lena", "skip", "mat do", "don't want", "not taking", "नहीं लेनी", "नहीं लेना"},
}


def normalize_reply(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    text = text.casefold().replace("’", "'").replace("\u200c", "").replace("\u200d", "")
    text = re.sub(r"\b([ap])\s*\.\s*m\.?", r"\1m", text)
    return " ".join(re.sub(r"[,!।॥;]", " ", text).strip(" .").split())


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
    dose: int = 0
    times: list[str] = field(default_factory=list)
    food_instruction: str = ""
    stock_count: int | None = None
    target_language: str | None = None
    detected_user_lang: str = "hi"
    used_gemini: bool = False
    missing_setup_fields: list[str] = field(default_factory=list)
    draft_fields: dict[str, Any] = field(default_factory=dict)
    unnamed_dose: bool = False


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
    result = text.lower().replace("o'clock", "")
    # Replace multi-word numbers first
    for phrase in sorted(WORD_NUMBERS.keys(), key=len, reverse=True):
        val = WORD_NUMBERS[phrase]
        result = re.sub(rf"\b{re.escape(phrase)}\b", str(val), result)
    return re.sub(r"\b([1-9]) (?:hundred|sau)\b", lambda m: str(int(m[1]) * 100), result)


def _extract_times_and_food(low: str) -> tuple[list[str], str]:
    times: list[str] = []
    food = ""

    # Food instructions
    instructions = {instruction for phrase, instruction in FOOD_PHRASES
                    if re.search(rf"(?<!\w)(?:{phrase})(?!\w)", low)}
    if "raat ko khane ke baad" in low and instructions == {"after dinner", "after meals"}:
        instructions.remove("after meals")
    if len(instructions) == 1:
        food = instructions.pop()

    # Explicit HH:MM or "9 baje" / "9 pm"
    replaced = _replace_number_words(low)
    replaced = re.sub(r"\b(1[0-2]|[1-9])\s+(?:oh\s+)?([0-5]?\d)\s*(am|pm)\b",
                      lambda m: f"{m[1]}:{int(m[2]):02d} {m[3]}", replaced)
    explicit_matches = re.findall(
        r"\b(?:(subah|dopahar|shaam|raat|morning|afternoon|evening|night)\s+(?:ko\s+|at\s+)?)?(\d{1,2})(?::(\d{1,2}))?\s*(am|pm|baje)?\b", replaced
    )
    for daypart, hh_s, mm_s, period in explicit_matches:
        if not period and not mm_s and not daypart:
            continue
        hh = int(hh_s)
        mm = int(mm_s) if mm_s else 0
        if hh > 23 or mm > 59 or len(mm_s) == 1:
            return [], food
        if period in ("am", "pm"):
            if not 1 <= hh <= 12:
                return [], food
            hh = hh % 12 + (12 if period == "pm" else 0)
        elif period == "baje" or daypart:
            if not daypart and not mm_s and hh <= 12:
                return [], food
            if daypart in ("dopahar", "shaam", "raat", "afternoon", "evening", "night") and hh < 12:
                hh += 12
            elif daypart in ("raat", "night") and hh == 12:
                hh = 0
        t_str = f"{hh:02d}:{mm:02d}"
        if t_str not in times:
            times.append(t_str)
    return times, food


FOOD_PHRASES = [
    (r"khali pet|empty stomach|nashte se pehle|before breakfast", "before breakfast"),
    (r"nashte ke baad|nashta ke baad|after breakfast", "after breakfast"),
    (r"before lunch", "before lunch"), (r"after lunch", "after lunch"),
    (r"before dinner", "before dinner"),
    (r"raat ko khane ke baad|after dinner", "after dinner"),
    (r"khane se pehle|before meals?|before food", "before meals"),
    (r"khane ke baad|after meals?|after food", "after meals"),
    (r"khane ke saath|with (?:food|meals?)", "with meals"),
]

HINDI_WORDS = {
    "आज": "aaj", "मुझे": "mujhe", "मेरी": "meri", "अपनी": "apni", "अपना": "apna", "मेरा": "mera", "कौन": "kaun",
    "कौनसी": "kaun si", "कौनसे": "kaun se", "सी": "si", "से": "se",
    "दवा": "dawai", "दवाई": "dawai", "दवाएँ": "dawai", "दवाएं": "dawai",
    "दवाइयाँ": "dawai", "दवाइयां": "dawai", "अगली": "agli", "अगला": "agla",
    "कब": "kab", "मैंने": "maine", "मैं": "main", "क्या": "kya", "कितनी": "kitni",
    "कितने": "kitne", "कितना": "kitna", "किस": "kis", "बची": "bachi", "बचा": "bacha",
    "बाकी": "baaki", "स्टॉक": "stock", "खत्म": "khatam", "ख़त्म": "khatam",
    "खतम": "khatam", "मेडिसिन": "medicine", "मेडिसीन": "medicine", "दवाओं": "dawai",
    "सुबह": "subah", "दोपहर": "dopahar", "शाम": "shaam", "रात": "raat",
    "बजे": "baje", "रोज": "roz", "रोज़": "roz", "प्रतिदिन": "daily",
    "एक": "one", "दो": "two", "तीन": "three", "चार": "four", "पाँच": "five",
    "पांच": "five", "छह": "six", "सात": "seven", "आठ": "eight", "नौ": "nine",
    "दस": "ten", "ग्यारह": "eleven", "बारह": "twelve",
    "गोली": "goli", "गोलियाँ": "goli", "गोलियां": "goli", "गोलियों": "goli",
    "टैबलेट": "tablet", "खाने": "khane", "नाश्ते": "nashte", "साथ": "saath",
    "के": "ke", "की": "ki", "का": "ka", "को": "ko", "पहले": "pehle", "बाद": "baad",
    "और": "aur", "या": "ya", "बार": "baar", "एमजी": "mg", "मिलीग्राम": "mg", "मिलिग्राम": "mg", "सौ": "sau",
    "ले": "le", "ली": "li", "लिया": "liya", "लीं": "li", "लूँगी": "lungi",
    "लूंगी": "lungi", "लूंगा": "lunga", "लूँगा": "lunga", "लेनी": "leni",
    "लेना": "lena", "लेने": "lene", "खा": "kha", "खाई": "khayi",
    "नहीं": "nahi", "नही": "nahi", "मत": "mat", "अभी": "abhi", "में": "mein",
    "हाँ": "haan", "हां": "haan", "जी": "ji", "सही": "sahi", "गलत": "galat",
    "है": "hai", "हैं": "hain", "हूँ": "hoon", "हूं": "hoon", "था": "tha",
    "सकती": "sakti", "सकता": "sakta", "सकते": "sakte", "चाहिए": "chahiye",
    "बंद": "band", "कर": "kar", "दूँ": "doon", "दूं": "doon", "करो": "karo",
    "खुराक": "dose", "ख़ुराक": "dose", "डोज़": "dose", "डबल": "double",
    "दोगुनी": "double", "दोगुना": "double", "बदलें": "badal", "बदल": "badal",
    "बढ़ा": "badha", "घटा": "ghata", "कम": "kam", "बीपी": "bp",
    "समय": "samay", "वक्त": "waqt", "नाम": "naam", "ताकत": "taakat", "करें": "karo",
    "दीजिए": "dijiye", "दीजिये": "dijiye", "रखें": "rakho", "रख": "rakh",
    "रद्द": "cancel", "जोड़ो": "add", "जोड़ें": "add", "जोड़ें": "add",
    "भेज": "bhej", "दोबारा": "again", "वाली": "wali", "वाला": "wala",
    "पत्ते": "patte", "पट्टे": "patte", "इस": "is", "पत्ता": "patta",
}

SPELLINGS = {
    "dawa": "dawai", "dava": "dawai", "davai": "dawai", "dawaiyan": "dawai",
    "dawaiyaan": "dawai", "kaunsi": "kaun si", "kaunse": "kaun se",
    "kon": "kaun", "konsi": "kaun si", "nhi": "nahi", "nahin": "nahi",
    "han": "haan", "baaki": "baaki", "baki": "baaki", "bad": "baad",
    "lungi": "lungi", "loongi": "lungi", "khatm": "khatam", "khatam": "khatam",
    "shaam": "shaam", "sham": "shaam", "goliyan": "goli", "goliyaan": "goli",
    "tablets": "tablets", "me": "me", "mai": "main", "mainey": "maine",
    "med": "medicine", "medication": "medicine", "milligrammes": "mg",
    "milligram": "mg", "milligrams": "mg", "microgram": "mcg", "micrograms": "mcg",
    "millilitre": "ml", "millilitres": "ml", "milliliters": "ml", "grams": "g",
}

TOKEN = re.compile(r"[a-z]+|[\u0900-\u0963\u0970-\u097f]+", re.IGNORECASE)
DOSE_UNIT = r"(?:goli|tablets?|pills?)"
NEGATIVE = r"\b(?:not|never|no|nahi|mat|haven't|didn't|don't|hadn't|hasn't|wouldn't|won't|cannot)\b"
UNCERTAIN = r"\b(?:might|maybe|probably|perhaps|think|guess|shayad|unsure|possibly|if)\b|शायद"
YES = r"(?:ji )?(?:yes|yeah|yep|haan)(?: ji| sahi(?: hai)?| (?:that(?: is|'s)|it(?: is|'s)) correct| correct| save(?: it)?| bhej do)?"
NO = r"(?:no|nahi)(?: cancel(?: it| karo| kijiye)?| galat(?: hai)?| sahi nahi hai| (?:that(?: is|'s)|it(?: is|'s)) (?:incorrect|wrong|not correct))?|cancel(?: it| karo| karein| kijiye)?|mat (?:bhejo|save karo)"

GENERIC_TAKEN = (
    r"(?:haan )?(?:maine )?(?:(?:abhi |aaj |yeh |apni |meri )?(?:dawai|goli|tablet) )?"
    r"(?:le ?li(?:ya)?|kha ?li|khayi)(?: (?:hai|hain|thi))?"
    r"|(?:yes )?(?:(?:i |i've )?(?:have |already )?(?:taken|took|had)(?: (?:it|this|that|my|the|today|now|already|medicine|tablet|dose|pill|meds))+|taken|done)"
)
LATER_REQUEST = (
    r"baad (?:mein|me)(?: (?:le )?(?:lungi|lunga|lena|leti|loonga))?|thodi der(?: baad)?"
    r"|(?:i(?: will|'ll) take (?:(?:it|my medicine|the dose) )?|remind (?:me )?)?"
    r"(?:later|snooze|in 15 minutes|15 minute)"
)
NOT_YET = (
    r"(?:nahi |abhi nahi )?(?:maine )?(?:abhi )?"
    r"(?:(?:apni |yeh |meri )?(?:dawai|goli|tablet) )?(?:abhi )?nahi (?:le )?li(?:ya)?(?: (?:hai|hain))?"
    r"|(?:i )?(?:(?:have not|haven't) taken|(?:did not|didn't) take)"
    r"(?:(?: it| my medicine| the dose))?(?: yet)?"
)
TAKEN_WORDS = r"\b(?:le ?li(?:ya)?|kha ?li|khayi|taken|took|had my)\b"

def _unnamed_later(text: str, active: bool) -> bool:
    pause = r"(?:abhi nahi|not now)"
    if re.fullmatch(rf"(?:{pause} )?(?:(?:{NOT_YET}) )?(?:{LATER_REQUEST})", text):
        return True
    return bool(re.fullmatch(pause, text) or (active and re.fullmatch(NOT_YET, text)))


VITAMIN_C = r"(?:vitamin|vit|विटामिन|विटमिन)\.?\s+(?:c|see|si|सी|सी॰)"
ADD_SETUP = r"(?:(?:please|kripya) )?(?:add|set up|save|register|set a reminder for|remind me to take)\b"

def _setup_name(words: str) -> str:
    return "Vitamin C" if re.fullmatch(VITAMIN_C, words) else words.title()


def normalize_intent(text: str) -> str:
    text = re.sub(r"बी\s+पी", "bp", normalize_reply(text))
    text = re.sub(r"मि\s*\.?\s*ग्रा\s*\.?(?![\u0900-\u097f])|\bm\s*\.\s*g\b\.?", "mg", text)
    text = re.sub(r"(\d)\s+mg\.(?=\s|$)", r"\1 mg", text)
    return TOKEN.sub(lambda m: HINDI_WORDS.get(m[0], SPELLINGS.get(m[0], m[0])), text)


def _extract_setup_fields(text: str, *, followup: bool = False, expected: str = "") -> dict[str, Any]:
    replaced = _replace_number_words(text)
    times, food = _extract_times_and_food(text)
    fields: dict[str, Any] = {}
    dose = re.search(rf"\b(\d+)\s*{DOSE_UNIT}\b", replaced)
    if dose and 1 <= int(dose[1]) <= 10:
        fields["dose"] = int(dose[1])
    if times and not re.search(r"\b(?:or|ya)\b", text):
        fields["times"] = times
    if food:
        fields["food_instruction"] = food
    strength = re.search(r"\b(\d+(?:\.\d+)?)\s*(mg|mcg|ml|g)\b", replaced)
    if strength:
        fields["strength"] = f"{strength[1]} {strength[2]}"
    frequency = re.search(r"\b(?:twice(?: a day| daily)?|2 (?:times|baar)|2x|subah (?:aur )?(?:shaam|raat)|morning and (?:evening|night))\b", replaced)
    if frequency:
        fields["_times_required"] = 2
    if re.search(r"\b(?:weekly|har hafte|alternate days?|every other day|as needed|if needed|zarurat|हफ्ते|साप्ताहिक)\b", text):
        fields["_unsupported_frequency"] = True

    if followup:
        # A bare number is only meaningful when the prompt named the field.
        if expected == "strength" and re.fullmatch(r"\d+(?:\.\d+)?", replaced):
            fields["strength"] = replaced
        if expected == "dose" and replaced.isdecimal() and 1 <= int(replaced) <= 10:
            fields["dose"] = int(replaced)
        if expected == "name" and not fields and re.fullmatch(r"[a-z\u0900-\u097f][a-z\u0900-\u097f .'-]{0,79}", text):
            if not re.search(r"\b(?:yes|haan|no|nahi|maybe|sure|okay|correct|galat|cancel|save|don't|not)\b", text):
                fields["name"] = _setup_name(text)
        return fields

    source = re.sub(r"^(?:(?:please|kripya) )?(?:(?:add|set up|schedule|set a reminder for|save|register|remind me to take|mujhe|meri) )+", "", text)
    if re.fullmatch(r"(?:(?:the|my|a) )?(?:new )?(?:medicine|dawai|tablet)", source):
        return fields
    source = re.sub(r"^(?:(?:the|my|a) )?(?:new )?(?:medicine|dawai)(?: called)?\s+", "", source)
    # Name runs up to strength, dose, timing or a food instruction. Preserve all name words.
    words = []
    for word in source.split():
        if word in WORD_NUMBERS or re.match(r"^\d", word) or word in {
            "at", "every", "daily", "roz", "subah", "dopahar", "shaam", "raat", "morning",
            "afternoon", "evening", "night", "after", "before", "with", "khane", "nashte",
            "khali", "once", "twice", "ki", "ko", "ke", "le", "leni", "lena",
        } or re.fullmatch(DOSE_UNIT, word):
            break
        if not re.fullmatch(r"[a-z\u0900-\u097f][a-z0-9\u0900-\u097f'-]*", word):
            break
        words.append(word)
    if words:
        name = " ".join(words)
        if name not in {"vit", "vitamin", "विटामिन", "विटमिन"}:
            fields["name"] = _setup_name(name)
        tail = _replace_number_words(" ".join(source.split()[len(words):]))
        # An unlabeled strength is accepted only immediately after the name, never from a time or dose.
        number = re.match(rf"(\d+(?:\.\d+)?)\b(?![:\d]|\s+(?:{DOSE_UNIT}|baje|am|pm)\b)", tail)
        if number and "strength" not in fields:
            fields["strength"] = number[1]
    return fields


def missing_setup_fields(draft: dict[str, Any]) -> list[str]:
    fields = {"name": "name", "strength": "strength", "dose": "dose", "times": "exact time",
              "food_instruction": "food instruction"}
    missing = [label for key, label in fields.items() if not draft.get(key)]
    if "exact time" not in missing and draft.get("_times_required") and len(draft["times"]) != draft["_times_required"]:
        missing.append("exact time")
    return missing


def setup_followup(text: str, draft: dict[str, Any]) -> dict[str, Any]:
    normalized = normalize_intent(text).removesuffix("?").strip()
    missing = missing_setup_fields(draft)
    correction = re.fullmatch(r"(?:not|nahi) (.+?) (?:make it|change it to|change to|instead|ki jagah) (.+)", normalized)
    if correction:
        previous, _ = _extract_times_and_food(correction[1])
        updated, _ = _extract_times_and_food(correction[2])
        if len(previous) == len(updated) == 1 and previous[0] in draft.get("times", []):
            new_times = sorted(set(updated[0] if t == previous[0] else t for t in draft["times"]))
            return {"times": new_times} if len(new_times) == len(draft["times"]) else {}
        return {}
    if re.search(NEGATIVE, normalized) or re.search(UNCERTAIN, normalized):
        return {}
    if re.search(r"\b(?:or|ya)\b", normalized):
        return {}
    # A correction names the field or contains an explicit replacement value.
    time_change = re.search(r"\b(?:change|correct|move|set|make|badal|karo|kar do|kar dijiye|rakho|rakh do)\b", normalized)
    if time_change:
        correction_fields = _extract_setup_fields(normalized, followup=True)
        if re.search(r"\b(?:name|naam)\b", normalized):
            name = re.search(r"(?:\b(?:name|naam)\b(?: to| is| hai)? )(.+?)(?: (?:karo|kar do|kar dijiye|rakho|rakh do))?$", normalized)
            if name and re.fullmatch(r"[a-z\u0900-\u097f][a-z0-9\u0900-\u097f .'-]{0,79}", name[1]):
                return {"name": _setup_name(name[1])}
            return {}
        if re.search(r"\b(?:strength|taakat|takat)\b", normalized):
            return {key: value for key, value in correction_fields.items() if key == "strength"}
        if re.search(r"\b(?:food|khane|nashte|breakfast|lunch|dinner)\b", normalized):
            return {key: value for key, value in correction_fields.items() if key == "food_instruction"}
        times = correction_fields.get("times")
        if times and (len(draft.get("times", [])) <= 1 or len(times) == len(draft["times"])):
            return {"times": times}
        return {}
    if not missing or "?" in normalize_intent(text):
        return {}
    fields = _extract_setup_fields(normalized, followup=True, expected=missing[0])
    key_by_label = {"name": "name", "strength": "strength", "dose": "dose",
                    "exact time": "times", "food instruction": "food_instruction"}
    return {key: fields[key] for label in missing if (key := key_by_label[label]) in fields}


def parse_with_rules(
    transcript: str, confidence: float | None = None, has_active_reminder: bool = False,
    has_pending_setup: bool = False, has_pending_disambiguation: bool = False,
) -> ParsedVoiceIntent:
    text = normalize_intent(transcript or "")
    lang = detect_utterance_language(transcript or "")
    def result(intent: str, **fields: Any) -> ParsedVoiceIntent:
        return ParsedVoiceIntent(intent=intent, detected_user_lang=lang, **fields)

    if not text or (confidence is not None and confidence < 0.55):
        return result("noise_unclear")
    if re.search(r"(?:hindi (?:mein|me|only)|speak in hindi|हिन्दी में|हिंदी (?:में|mein))", text):
        return result("set_language", target_language="hi")
    if re.search(r"(?:english (?:mein|me|please)|speak in english|angrezi (?:mein|me)|अंग्रेज़ी (?:में|mein)|अंग्रेजी (?:में|mein))", text):
        return result("set_language", target_language="en")
    if re.search(r"(?:speak in hinglish|hinglish (?:mein|me|please))", text):
        return result("set_language", target_language="hinglish")

    medical = (
        r"\b(?:should|can|could|may) i (?:stop|skip|take|change|increase|reduce)\b",
        r"\b(?:stop (?:this|my|the) (?:tablet|medicine|pill)|band kar|chhod (?:doon|du)|double dose|take twice as much)\b",
        r"\b(?:change|increase|reduce|adjust|lower|raise|halve|double)\b.{0,32}\b(?:dose|dosage|tablets?|pills?|goli)\b",
        r"\b(?:dose|goli)\b.{0,24}\b(?:double|doguna|duguna|badha|ghata|kam kar|badal)\b",
        r"\b(?:kya main|main kya|dawai|goli|dose)\b.{0,90}\b(?:le|leni|lena|kha|kar)\s+(?:sakta|sakti|sakte|chahiye)\b",
        r"\b(?:should i take|kaun si (?:dawai|goli) loon|side effects?|chakkar|headache|sar dard|bukhar|fever)\b",
        r"(?:चक्कर|बुखार|सिर दर्द|साइड इफेक्ट)",
    )
    if any(re.search(pattern, text) for pattern in medical):
        return result("medical_advice")
    question = "?" in text or bool(re.search(r"\b(?:kya|kab|kaun|kis|kitni|kitna|kitne|which|what|when|how|does|did i|have i)\b", text))
    if has_pending_setup or has_pending_disambiguation:
        if not question and re.fullmatch(YES, text):
            return result("confirm_yes")
        if not question and re.fullmatch(NO, text):
            return result("confirm_no")

    if re.search(r"\b(?:last night's?|kal raat)\b", text):
        return result("query_last_night")
    if re.search(r"\b(?:finishing soon|running low|khatam|low stock|stock (?:is )?(?:low|kam)|kam stock)\b", text) and (question or "soon" in text or "running low" in text):
        return result("query_finishing_soon")
    if re.search(r"\b(?:next|agli|agla)\b", text) and re.search(r"\b(?:medicines?|dose|tablet|dawai|goli)\b", text):
        return result("query_next_dose")
    if re.search(r"\b(?:bachi|bacha|left|remaining|stock)\b", text) and (
        re.search(r"\b(?:kitna|kitni|kitne|how many|how much|stock of|does)\b", text)
    ):
        return result("query_stock", medicine_query=normalize_reply(transcript))
    has_medicine = re.search(r"\b(?:medicines?|doses?|tablets?|dawai|goli)\b", text)
    left_today = re.search(r"\b(?:baaki|remaining|still|due|leni|lena|take)\b", text)
    if has_medicine and (re.search(r"\b(?:aaj|today|today's)\b", text) or (question and left_today and "baaki" in text)):
        if question or "scheduled today" in text or "today's medicines" in text or "due today" in text or "aaj ki dawai" in text:
            return result("query_today_due" if left_today else "query_today_schedule")

    if not question and not re.search(NEGATIVE, text) and not re.search(r"\b(?:or|ya)\b", text) and re.search(r"\b(?:left|bachi|bacha|strip has|patt[ae] mein|stock)\b", text):
        replaced = _replace_number_words(text)
        count = re.search(rf"\b(\d+)\s*(?:{DOSE_UNIT}|left|bachi)\b|\bstock\s+(?:is\s+)?(\d+)\b", replaced)
        if count:
            return result("refill_stock", medicine_query=normalize_reply(transcript), stock_count=int(count[1] or count[2]))

    if not question and not re.search(UNCERTAIN, text) and not re.search(r"\b(?:or|ya)\b", text):
        if _unnamed_later(text, has_active_reminder):
            return result("dose_snooze", unnamed_dose=True)
        if re.search(TAKEN_WORDS, text) and re.search(r"\b(?:later|baad (?:mein|me))\b", text):
            return result("dose_reply_unclear")
        if not re.search(NEGATIVE, text):
            if re.fullmatch(GENERIC_TAKEN, text):
                return result("dose_taken", unnamed_dose=True)
            if re.search(r"\b(?:le ?li(?:ya)?|kha ?li|khayi|taken|took|had my)\b", text):
                return result("dose_taken", medicine_query=normalize_reply(transcript))
            if re.search(r"\b(?:snooze|remind (?:me )?later|baad mein)\b", text):
                return result("dose_snooze", medicine_query=normalize_reply(transcript))
        if re.fullmatch(r"skip|nahi leni|nahi lena|mat do|don't want|not taking", text):
            return result("dose_skip", unnamed_dose=True)
        if re.search(r"\b(?:skip|nahi leni|nahi lena)\b", text):
            return result("dose_skip", medicine_query=normalize_reply(transcript))

    if has_pending_setup and not re.match(ADD_SETUP, text):
        return result("setup_followup", medicine_query=transcript)

    setup_cue = re.search(r"\b(?:add|set up|schedule|roz|daily|subah|shaam|raat|morning|evening|night|nashte|khane|breakfast|dinner|twice|baje|mg|mcg)\b|\b\d{1,2}(?::\d{2}|\s*(?:am|pm)\b)", text)
    if not question and setup_cue and not re.search(NEGATIVE, text) and not re.search(UNCERTAIN, text):
        draft = _extract_setup_fields(text)
        if draft or re.match(r"^(?:please )?(?:add|schedule|set up)\b", text):
            missing = missing_setup_fields(draft)
            return result("setup_incomplete" if missing or draft.get("_unsupported_frequency") else "setup_medicine",
                          medicine_query=draft.get("name", ""), strength=draft.get("strength", ""),
                          dose=draft.get("dose", 0), times=draft.get("times", []),
                          food_instruction=draft.get("food_instruction", ""), draft_fields=draft,
                          missing_setup_fields=missing)
    return result("unknown", medicine_query=transcript)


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
    if gemini_res is not None and gemini_res.intent in {
        "query_today_due", "query_finishing_soon", "query_last_night", "medical_advice",
    }:
        return gemini_res

    return rule_res
