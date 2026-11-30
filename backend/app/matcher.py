"""Deterministic plain-code medicine name matching against the user's saved list only."""

from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Sequence

from .models import Medicine

# Common Hinglish/Hindi filler words stripped before matching medicine names
_STOP_WORDS = {
    "tablet",
    "tablets",
    "goli",
    "goliya",
    "goliyan",
    "dawai",
    "dawa",
    "medicine",
    "wali",
    "wala",
    "ki",
    "ka",
    "ke",
    "mein",
    "le",
    "li",
    "liya",
    "khayi",
    "kha",
    "subah",
    "shaam",
    "raat",
    "dopahar",
    "morning",
    "evening",
    "night",
    "today",
    "aaj",
    "kal",
    "nahi",
    "leni",
    "baad",
    "have",
    "taken",
    "my",
    "the",
    "for",
    "please",
    "left",
    "bachi",
    "hain",
    "hai",
    "strip",
    "patta",
    "patte",
}


@dataclass
class MatchResult:
    """Result of matching spoken text against the user's saved medicine list."""

    status: str  # "matched" | "ambiguous" | "not_found"
    medicine: Medicine | None = None
    candidates: list[Medicine] = None  # type: ignore[assignment]
    score: float = 0.0

    def __post_init__(self) -> None:
        if self.candidates is None:
            self.candidates = []


def _normalize(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\u0900-\u0963\u0970-\u097f\s]", " ", text.lower().translate(str.maketrans("०१२३४५६७८९", "0123456789")))
    return re.sub(r"\s+", " ", cleaned).strip()


def _extract_candidate_tokens(spoken: str) -> list[str]:
    norm = _normalize(spoken)
    tokens = [t for t in norm.split() if t and t not in _STOP_WORDS and not t.isdigit()]
    return tokens


def _phonetic_skeleton(word: str) -> str:
    """Simple phonetic normalization tailored for Indian English / Hindi accents."""
    w = _normalize(word).replace(" ", "")
    replacements = [
        ("ph", "f"),
        ("th", "t"),
        ("dh", "d"),
        ("kh", "k"),
        ("gh", "g"),
        ("bh", "b"),
        ("aa", "a"),
        ("ee", "i"),
        ("oo", "u"),
        ("ai", "e"),
        ("au", "o"),
        ("v", "w"),
        ("z", "s"),
        ("c", "k"),
        ("y", "i"),
    ]
    for src, dst in replacements:
        w = w.replace(src, dst)
    # Collapse consecutive duplicate letters
    collapsed = re.sub(r"(.)\1+", r"\1", w)
    return collapsed


def _score_medicine(spoken: str, tokens: list[str], med: Medicine) -> float:
    norm_spoken = _normalize(spoken)
    med_name_norm = _normalize(med.name)
    med_full = _normalize(f"{med.name} {med.strength}")

    if not med_name_norm:
        return 0.0

    # When the name is followed by an explicit strength, require a match.
    named = re.search(rf"(?<!\S){re.escape(med_name_norm)}(?!\S)(?:\s+(\d+)\b(?!\s+(?:tablets?|goli|pills?)\b))?", norm_spoken)
    if named:
        stored_strength = re.findall(r"\d+", med.strength or "")
        if named[1] and stored_strength:
            return 1.0 if stored_strength[0] == named[1] else 0.0
        return 0.96

    # Check user-defined aliases (e.g. "bp", "sugar", "thyroid", "heart")
    alias_list = [a.strip().lower() for a in (med.aliases or "").split(",") if a.strip()]
    for alias in alias_list:
        if re.search(rf"(?<!\S){re.escape(_normalize(alias))}(?!\S)", norm_spoken):
            return 0.90

    # Token-level fuzzy + phonetic similarity against the medicine's base name
    med_words = med_name_norm.split()
    best = 0.0
    for tok in tokens:
        if len(tok) < 2:
            continue
        for mw in med_words:
            # Prefix match (e.g. "tel" against "telma" / "telsar")
            if mw.startswith(tok) and len(tok) >= 3:
                best = max(best, 0.78 if len(tok) < len(mw) else 0.95)
            seq_ratio = SequenceMatcher(None, tok, mw).ratio()
            phon_ratio = SequenceMatcher(
                None, _phonetic_skeleton(tok), _phonetic_skeleton(mw)
            ).ratio()
            combined = 0.55 * seq_ratio + 0.45 * phon_ratio
            best = max(best, combined)

    # Full phrase fallback
    phrase_ratio = SequenceMatcher(None, " ".join(tokens), med_full).ratio()
    # Scores at or above 0.90 represent an explicit name or configured alias.
    return min(0.89, round(max(best, phrase_ratio * 0.9), 4))


def match_saved_medicine(
    spoken_text: str,
    saved_medicines: Sequence[Medicine],
    min_threshold: float = 0.68,
    ambiguity_gap: float = 0.10,
) -> MatchResult:
    """
    Match spoken words ONLY against the user's saved medicines.

    - Returns "matched" when one saved medicine clearly wins.
    - Returns "ambiguous" when two or more saved medicines sound similar or tie closely.
    - Returns "not_found" when nothing in the user's saved list matches sufficiently.
    """
    active_meds = [m for m in saved_medicines if getattr(m, "active", True)]
    if not active_meds or not spoken_text.strip():
        return MatchResult(status="not_found", candidates=[])

    norm_spoken = _normalize(spoken_text)
    named = [med for med in active_meds if _normalize(med.name) and
             re.search(rf"(?<!\S){re.escape(_normalize(med.name))}(?!\S)", norm_spoken)]
    tokens = _extract_candidate_tokens(spoken_text)
    scored: list[tuple[float, Medicine]] = []
    for med in named or active_meds:
        score = _score_medicine(spoken_text, tokens, med)
        if score >= min_threshold:
            scored.append((score, med))

    if not scored:
        return MatchResult(status="not_found", candidates=[])

    scored.sort(key=lambda item: item[0], reverse=True)
    top_score, top_med = scored[0]

    # If top score is near-exact (e.g. exact name spoken) and second isn't also exact, return matched
    close_competitors = [
        med
        for score, med in scored[1:]
        if (top_score - score) <= ambiguity_gap or (top_score < 0.92 and score >= min_threshold)
    ]

    # Check if two distinct saved medicines share a very close score or phonetic prefix
    if close_competitors:
        # Exception: exact full name match beats a partial fuzzy match
        norm_spoken = _normalize(spoken_text)
        exact_matches = [
            med
            for _, med in scored
            if re.search(rf"(?<!\S){re.escape(_normalize(med.name))}(?!\S)", norm_spoken)
        ]
        if len(exact_matches) == 1:
            return MatchResult(status="matched", medicine=exact_matches[0], candidates=[exact_matches[0]], score=top_score)
        candidates = [top_med] + close_competitors[:2]
        return MatchResult(status="ambiguous", candidates=candidates, score=top_score)

    return MatchResult(status="matched", medicine=top_med, candidates=[top_med], score=top_score)
