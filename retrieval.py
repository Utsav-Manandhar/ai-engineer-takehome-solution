"""BM25 over whole KB documents, with a small gloss map so romanized-Nepali and
Devanagari queries reach the English docs. No model, no embeddings.

Whole documents, not fixed-size chunks: the longest doc (04-membership-pricing) is ~3k
chars, and splitting it separates the Premium price from the Jhamsikhel surcharge.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from pathlib import Path

KB_DIR = Path(__file__).parent / "kb"

# Query-side expansion: romanized Nepali / Devanagari / colloquial -> English KB vocabulary.
# shortcut: hand-built from the KB's own vocabulary; a real tenant needs this generated per KB.
GLOSS = {
    "kati": "price cost", "parcha": "price cost", "parchha": "price cost", "charge": "price",
    "paisa": "price", "rate": "price", "monthly": "monthly month", "mahina": "month",
    "khulcha": "opening hours", "khulchha": "opening hours", "khulne": "opening hours", "baje": "hours",
    "banda": "closed", "aaitabar": "sunday", "sanibar": "saturday", "weekdays": "monday friday",
    "kaha": "branches address locations", "sakha": "branch", "gym": "gym",
    "tirna": "payment pay", "tirne": "payment pay", "bata": "", "esewa": "esewa payment",
    "trainer": "personal training", "session": "personal training session",
    "milcha": "", "cha": "", "chha": "", "chhaina": "", "ma": "", "ko": "", "pani": "",
    "online": "online recorded classes", "ghar": "online", "class": "classes", "classes": "classes",
    "plan": "plan membership", "join": "membership trial", "dashain": "dashain holidays",
    "wifi": "wifi", "brand": "equipment", "technogym": "equipment", "discount": "discount",
    "college": "student",
    # Devanagari
    "शुल्क": "price fee", "कति": "price cost", "मासिक": "monthly", "सदस्यता": "membership",
    "खुल्छ": "opening hours", "आइतबार": "sunday", "सौना": "sauna", "शाखा": "branch", "शाखामा": "branch",
    "किस्ता": "instalment emi", "किस्तामा": "instalment emi", "प्रिमियम": "premium", "परीक्षण": "trial",
    "बुक": "book trial", "वर्षको": "age", "भर्ना": "membership age", "गर्भवती": "pregnant medical clearance",
    "प्रोटिन": "protein supplements", "बक्सिङ": "boxing classes", "योग": "yoga schedule",
    "मङ्गलबार": "tuesday schedule", "महिलाका": "women-only", "महिला": "women-only",
    "ट्रेडमिल": "equipment treadmill", "बीमा": "insurance", "कर्पोरेट": "corporate", "छुट": "discount",
    "दशैंमा": "dashain holidays", "कार्डबाट": "card payment refund", "फिर्ता": "refund",
    "थमेल": "thamel", "बालुवाटार": "baluwatar", "झम्सिखेल": "jhamsikhel",
}

_TOKEN = re.compile(r"[a-z0-9]+|[ऀ-ॿ]+")


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


def expand(query: str) -> list[str]:
    out = []
    for t in tokenize(query):
        out.append(t)
        out.extend(tokenize(GLOSS.get(t, "")))
    return out


class BM25:
    def __init__(self, docs: list[tuple[str, str]], k1: float = 1.4, b: float = 0.75):
        self.docs = docs
        self.tfs = [Counter(tokenize(t)) for _, t in docs]
        self.lens = [sum(tf.values()) for tf in self.tfs]
        self.avg = sum(self.lens) / len(self.lens)
        df = Counter(w for tf in self.tfs for w in tf)
        n = len(docs)
        self.idf = {w: math.log(1 + (n - c + 0.5) / (c + 0.5)) for w, c in df.items()}
        self.k1, self.b = k1, b

    def scores(self, query: str) -> list[float]:
        q = expand(query)
        res = []
        for tf, ln in zip(self.tfs, self.lens):
            s = 0.0
            for w in q:
                f = tf.get(w)
                if f:
                    s += self.idf[w] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * ln / self.avg))
            res.append(s)
        return res

    def top(self, query: str, k: int = 4) -> list[tuple[str, str, float]]:
        sc = self.scores(query)
        order = sorted(range(len(sc)), key=lambda i: -sc[i])
        return [(self.docs[i][0], self.docs[i][1], sc[i]) for i in order[:k] if sc[i] > 0]


def load_kb() -> list[tuple[str, str]]:
    return [(p.name, p.read_text(encoding="utf-8")) for p in sorted(KB_DIR.glob("*.md"))]
