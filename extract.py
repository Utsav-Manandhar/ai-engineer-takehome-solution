"""Deterministic lead-field extraction and script detection. No model calls.

Every function here is pure: text in, value out, so each is unit-tested on its own
(test_extract.py) and scored against all 60 labels by the harness.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

PROFILE = json.loads((Path(__file__).parent / "business_profile.json").read_text(encoding="utf-8"))
BUSINESS_NUMBERS = {re.sub(r"\D", "", n) for n in PROFILE["business_contact_numbers"]}

_DEVA_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

# Digit words: romanized Nepali, Devanagari Nepali, English.
_DIGIT_WORDS = {
    "sunya": "0", "shunya": "0", "suna": "0", "zero": "0", "शून्य": "0", "सुन्य": "0",
    "ek": "1", "one": "1", "एक": "1",
    "do": "2", "dui": "2", "two": "2", "दुई": "2",
    "teen": "3", "tin": "3", "three": "3", "तीन": "3", "तिन": "3",
    "char": "4", "chaar": "4", "four": "4", "चार": "4",
    "panch": "5", "paanch": "5", "pach": "5", "five": "5", "पाँच": "5", "पाँच": "5", "पांच": "5",
    "chha": "6", "chhe": "6", "cha": "6", "six": "6", "छ": "6",
    "sat": "7", "saat": "7", "seven": "7", "सात": "7",
    "aath": "8", "ath": "8", "eight": "8", "आठ": "8",
    "nau": "9", "nine": "9", "नौ": "9",
}
# "chha"/"cha"/"ek"/"do" are also everyday words, so only a run of >= 7 digit words counts.
_MIN_WORD_RUN = 7


def words_to_digits(text: str) -> str:
    tokens = re.findall(r"\S+", text)
    out, run = [], []

    def flush():
        if len(run) >= _MIN_WORD_RUN:
            out.append("".join(_DIGIT_WORDS[t] for t in run))
        else:
            out.extend(run)
        run.clear()

    for tok in tokens:
        key = tok.lower().strip(".,!?।")
        if key in _DIGIT_WORDS:
            run.append(key)
        else:
            flush()
            out.append(tok)
    flush()
    return " ".join(out)


def normalise_phone(raw: str) -> str | None:
    """Digits only; valid Nepali mobile (97/98 + 8) or Kathmandu landline (01 + 7)."""
    d = re.sub(r"\D", "", (raw or "").translate(_DEVA_DIGITS))
    if d.startswith("977") and len(d) in (12, 13):
        d = d[3:]
    if len(d) == 10 and d[:2] in ("97", "98"):
        return d
    # shortcut: landlines stay 9 digits, which contradicts the README's "10 digits" rule (see NOTES.md)
    if len(d) == 9 and d.startswith("01"):
        return d
    return None


# A digit, then 8-12 more digits each separated by at most 4 non-letter chars (spaces, dashes, emoji).
_PHONE_RUN = re.compile(r"\d(?:[^\w\n]{0,4}\d){8,12}")


def extract_phone(message: str) -> str | None:
    text = words_to_digits(message.translate(_DEVA_DIGITS))
    for m in _PHONE_RUN.finditer(text):
        p = normalise_phone(m.group())
        if p and p not in BUSINESS_NUMBERS:
            return p
    return None


_BRANCH_ALIASES = {
    "Thamel": ["thamel", "thamal", "थमेल"],
    "Baluwatar": ["baluwatar", "baluwater", "baluatar", "baluwatar", "बालुवाटार", "बालुवाटर"],
    "Jhamsikhel": ["jhamsikhel", "jhamshikhel", "jhamsikel", "jhamsekhel", "झम्सिखेल", "झमसिखेल"],
}


def extract_branch(message: str) -> str | None:
    low = message.lower()
    found = {b for b, aliases in _BRANCH_ALIASES.items() if any(a in low for a in aliases)}
    # Two branches named = comparison, not a preference. Precision over recall.
    return found.pop() if len(found) == 1 else None


_NAME_PATTERNS = [
    re.compile(r"\b[Mm]y name is ([A-Z][a-z]+(?: [A-Z][a-z]+)?)"),
    re.compile(r"\b(?:I'm|I am|this is) ([A-Z][a-z]+(?: [A-Z][a-z]+)?)\b"),
    re.compile(r"\b[Mm]ero (?:naam|nam|name) ([A-Z][a-z]+(?: [A-Z][a-z]+)?)(?= ho| hu| cha|[,.।]|$)"),
    re.compile(r"मेरो नाम ([\u0900-\u0963\u0966-\u097F]+(?: [\u0900-\u0963\u0966-\u097F]+)??)(?= हो|।|,|$)"),
]
_NOT_NAMES = {"Looking", "Moving", "Interested", "Here", "Not", "Sir"}


def extract_name(message: str) -> str | None:
    for pat in _NAME_PATTERNS:
        m = pat.search(message)
        if m:
            name = m.group(1).strip()
            if name.split()[0] not in _NOT_NAMES:
                return name
    return None


def extract_lead(message: str) -> dict:
    """Fields come from the customer's message only: bot turns quote the business's own numbers."""
    return {"name": extract_name(message), "phone": extract_phone(message), "preferred_branch": extract_branch(message)}


_DEVA = re.compile(r"[ऀ-ॿ]")
_LATIN = re.compile(r"[A-Za-z]")


def script_of(text: str) -> str:
    d, l = len(_DEVA.findall(text)), len(_LATIN.findall(text))
    if d == 0 and l == 0:
        return "latin"
    return "devanagari" if d > l else "latin"
