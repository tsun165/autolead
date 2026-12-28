"""When a milestone happened, read by code from the words around it (chat.md: ngày xảy ra tách khỏi ngày ghi).

"08/10: anh An lái thử", "hôm thứ Bảy đã cọc", "hôm qua gọi không nghe" → an absolute date, 0 token.
Only the clause holding the milestone's quote is read, the date nearest the quote wins, and a date
after `today` is never a day something already happened ("hẹn giao xe 20/10"). Nothing found → None,
and the caller keeps the day the note was written. A note typed without diacritics ("hom qua", "thu 7 tuan
truoc") is read with the same patterns, folded (ADR-048).
"""

import re
from datetime import date, timedelta

from src.agents.chat import fold

WEEKDAYS = {"hai": 0, "2": 0, "ba": 1, "3": 1, "tư": 2, "4": 2, "năm": 3, "5": 3, "sáu": 4, "6": 4, "bảy": 5, "7": 5}
_DMY = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?(?![\d/])")
_RELATIVE = re.compile(r"hôm\s+nay|(sáng|trưa|chiều|tối)\s+nay|hôm\s+qua|(sáng|trưa|chiều|tối)\s+qua|hôm\s+kia", re.I)
_DAYS_AGO = re.compile(r"(\d{1,2})\s+ngày\s+trước", re.I)
_WEEKDAY = re.compile(r"(?<!\w)(thứ\s+(hai|ba|tư|năm|sáu|bảy|[2-7])|chủ\s+nhật)(\s+tuần\s+trước)?(?!\w)", re.I)
_CLAUSE = re.compile(r"[^.;!?\n]+")
_PATTERNS = (_DMY, _RELATIVE, _DAYS_AGO, _WEEKDAY)
_FOLDED = tuple(re.compile(fold.fold_pattern(p.pattern), p.flags) for p in _PATTERNS)  # "hom qua", "thu 7"
_WEEKDAY_NAMES = {**WEEKDAYS, **{fold.fold(k): v for k, v in WEEKDAYS.items()}}  # "bảy" and "bay"


def _clause(message: str, quote: str) -> tuple[str, int] | None:
    """(clause, position of the quote inside it)."""
    words = quote.split()
    found = re.search(r"\s+".join(map(re.escape, words)), message, re.I) if words else None
    if not found:
        return None
    for m in _CLAUSE.finditer(message):
        if m.start() <= found.start() < m.end():
            return m.group(0), found.start() - m.start()
    return None


def _candidates(clause: str, today: date, patterns: tuple = _PATTERNS) -> list[tuple[int, date]]:
    dmy, relative, days_ago, weekday = patterns
    out: list[tuple[int, date]] = []
    for m in dmy.finditer(clause):
        d, mo, y = int(m.group(1)), int(m.group(2)), m.group(3)
        year = (int(y) + 2000 if len(y) == 2 else int(y)) if y else today.year
        try:
            day = date(year, mo, d)
            # "28/12" said in January is last year; "20/10" said on 09/10 stays ahead (an appointment) and is dropped.
            if not y and day > today + timedelta(days=60):
                day = date(year - 1, mo, d)
        except ValueError:  # 31/02, or 29/02 outside a leap year
            continue
        out.append((m.start(), day))
    for m in relative.finditer(clause):
        word = m.group(0).lower()
        back = 2 if "kia" in word else 1 if "qua" in word else 0
        out.append((m.start(), today - timedelta(days=back)))
    for m in days_ago.finditer(clause):
        out.append((m.start(), today - timedelta(days=int(m.group(1)))))
    for m in weekday.finditer(clause):
        target = 6 if fold.fold(m.group(1)).startswith("chu") else _WEEKDAY_NAMES[m.group(2).lower()]
        if m.group(3):  # "thứ Bảy tuần trước": that day of last week (weeks start on Monday)
            day = today - timedelta(days=today.weekday() + 7) + timedelta(days=target)
        else:  # the last such day before today
            day = today - timedelta(days=(today.weekday() - target) % 7 or 7)
        out.append((m.start(), day))
    return out


def occurred_on(message: str, quote: str, today: date) -> date | None:
    patterns = _PATTERNS
    if not fold.has_marks(message):  # typed without diacritics: read on folded text (ADR-048)
        message, quote, patterns = fold.fold(message), fold.fold(quote), _FOLDED
    found = _clause(message, quote)
    if not found:
        return None
    clause, at = found
    past = [(abs(pos - at), day) for pos, day in _candidates(clause, today, patterns) if day <= today]
    return min(past)[1] if past else None
