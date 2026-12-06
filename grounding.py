"""Deterministic check that a reply invents no figures. No model calls.

A figure (a number of 2+ digits, or a clock time) in the reply is grounded if it appears in
the KB, in the customer's message, or in the business profile, or if it is the sum or
difference of two other grounded figures in the same reply (e.g. 8,500 + 500 = 9,000).
Single-digit numbers are not checked: too many legitimate uses ("2 sessions", "3 branches")
and a wrong price or phone number always has more digits.
shortcut: products/percentages (15% off 5,200 = 4,420) are flagged; add if replies need them.
"""
from __future__ import annotations

import re

_DEVA = str.maketrans("०१२३४५६७८९", "0123456789")
_TIME = re.compile(r"\b(\d{1,2})[:.](\d{2})\b")
_NUM = re.compile(r"\d[\d,]*\d|\d")


def figures(text: str) -> tuple[set[str], set[int]]:
    """Returns (clock times as 'HH:MM', integers with 2+ digits)."""
    t = text.translate(_DEVA)
    times = {f"{int(h):02d}:{m}" for h, m in _TIME.findall(t)}
    rest = _TIME.sub(" ", t)
    nums = {int(n.replace(",", "")) for n in _NUM.findall(rest) if len(n.replace(",", "")) >= 2}
    return times, nums


def ungrounded(reply: str, *sources: str) -> list[str]:
    allowed_times, allowed_nums = set(), set()
    for s in sources:
        t, n = figures(s)
        allowed_times |= t
        allowed_nums |= n
    digits = {re.sub(r"\D", "", s.translate(_DEVA)) for s in sources}  # phones typed as "984 - 102 - 3344"
    times, nums = figures(reply)
    grounded = nums & allowed_nums
    bad = [t for t in sorted(times - allowed_times) if not _derived_time(t, allowed_times, allowed_nums)]
    for n in sorted(nums - allowed_nums):
        derived = any(a + b == n or abs(a - b) == n for a in grounded for b in grounded)
        typed = n >= 1_000_000 and any(str(n) in d for d in digits)
        if not (derived or typed):
            bad.append(f"{n:,}")
    return bad


def _mins(t: str) -> int:
    h, m = t.split(":")
    return int(h) * 60 + int(m)


def _derived_time(t: str, times: set[str], nums: set[int]) -> bool:
    """A time that is a KB time minus/plus a KB minute count, e.g. last entry 21:30 - 45 min = 20:45."""
    x = _mins(t)
    return any(abs(_mins(k) - x) == n for k in times for n in nums if n < 120)
