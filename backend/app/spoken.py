"""Speech labels for canonical schedule times, quantities, and food instructions."""

from __future__ import annotations

HI = (
    "शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस "
    "बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस "
    "पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस "
    "सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ"
).split()
EN = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = {20: "twenty", 30: "thirty", 40: "forty", 50: "fifty"}
FOOD_HI = {
    "before breakfast": "नाश्ते से पहले", "after breakfast": "नाश्ते के बाद",
    "before meals": "खाने से पहले", "after meals": "खाने के बाद",
    "before lunch": "दोपहर के खाने से पहले", "after lunch": "दोपहर के खाने के बाद",
    "before dinner": "रात के खाने से पहले", "after dinner": "रात के खाने के बाद",
    "with meals": "खाने के साथ",
}


def spoken_number(number: int | float, lang: str) -> str:
    if number == int(number) and 0 <= number < 60:
        n = int(number)
        if lang == "hi":
            return HI[n]
        if n < 20:
            return EN[n]
        tens, remainder = divmod(n, 10)
        return TENS[10 * tens] + ("-" + EN[remainder] if remainder else "")
    return str(number).translate(str.maketrans("0123456789", "०१२३४५६७८९")) if lang == "hi" else str(number)


def spoken_time(hhmm: str, lang: str) -> str:
    hour, minute = map(int, hhmm.split(":")[:2])
    h = hour % 12 or 12
    if lang == "en":
        if (hour, minute) == (0, 0):
            return "midnight"
        if (hour, minute) == (12, 0):
            return "noon"
        period = "at night" if hour < 5 or hour >= 20 else "in the morning" if hour < 12 else "in the afternoon" if hour < 17 else "in the evening"
        minutes = (" oh" if minute < 10 else "") + " " + spoken_number(minute, "en") if minute else ""
        return f"{EN[h]}{minutes} {period}"
    period = "रात" if hour < 5 or hour >= 20 else "सुबह" if hour < 12 else "दोपहर" if hour < 17 else "शाम"
    if minute == 15:
        clock = f"सवा {HI[h]} बजे"
    elif minute == 30:
        clock = {1: "डेढ़ बजे", 2: "ढाई बजे"}.get(h, f"साढ़े {HI[h]} बजे")
        if period == "रात":
            period += " के"
    elif minute == 45:
        clock = f"पौने {HI[h % 12 + 1]} बजे"
    elif minute:
        clock = f"{HI[h]} बजकर {HI[minute]} मिनट"
    else:
        clock = f"{HI[h]} बजे"
    return f"{period} {clock}"


def spoken_food(instruction: str, lang: str) -> str:
    return FOOD_HI.get(instruction, instruction) if lang == "hi" else instruction


def spoken_strength(strength: str, lang: str) -> str:
    value, _, unit = strength.partition(" ")
    try:
        number = spoken_number(int(value), lang)
    except ValueError:
        number = value
    units = (
        {"mg": "मिलीग्राम", "mcg": "माइक्रोग्राम", "ml": "मिलीलीटर", "g": "ग्राम"}
        if lang == "hi" else {"mg": "milligrams", "mcg": "micrograms", "ml": "millilitres", "g": "grams"}
    )
    return " ".join(filter(None, (number, units.get(unit, unit))))
