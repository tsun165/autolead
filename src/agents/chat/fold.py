"""Vietnamese text without diacritics, to match notes typed without them (A2.7).

Folding only FINDS text. What is stored or shown is always the message's own spelling: each folded
character keeps the index of the original character it came from, so a match maps back to the
original span without index arithmetic on a normalised string.
"""

import re
import unicodedata


def _fold_char(ch: str) -> str:
    if ch in "đĐ":
        return "d"
    return "".join(c for c in unicodedata.normalize("NFKD", ch.lower()) if not unicodedata.combining(c))


def fold(text: str | None) -> str:
    """Lower case, no diacritics, one space between words."""
    return re.sub(r"\s+", " ", "".join(_fold_char(c) for c in (text or ""))).strip()


def fold_pattern(pattern: str) -> str:
    """A regex with its Vietnamese letters folded; ASCII (escapes such as \\S, classes) untouched."""
    return "".join(c if c.isascii() else _fold_char(c) for c in pattern)


def has_marks(text: str | None) -> bool:
    """Typed with Vietnamese diacritics: a letter that folding changes beyond its case."""
    return any(c.isalpha() and _fold_char(c) != c.lower() for c in text or "")


def search(pattern: str, text: str | None):
    """`re.search` that also reads text typed without diacritics: accented text keeps the accented pattern
    (folding would merge words such as "chưa" and "chua"); unaccented text is matched against the folded pattern."""
    text = text or ""
    if has_marks(text):
        return re.search(pattern, text, re.I)
    return re.search(fold_pattern(pattern), fold(text), re.I)


def _mapped(text: str) -> tuple[str, list[int]]:
    """`text` folded character by character, with the index in `text` of every folded character."""
    folded: list[str] = []
    where: list[int] = []
    for i, ch in enumerate(text):
        for f in " " if ch.isspace() else _fold_char(ch):
            folded.append(f)
            where.append(i)
    return "".join(folded), where


def _back(text: str, where: list[int], start: int, end: int) -> tuple[int, int]:
    first, last = where[start], where[end - 1] + 1
    while last < len(text) and unicodedata.combining(text[last]):  # marks written as separate characters
        last += 1
    return first, last


def find(quote: str | None, text: str | None) -> tuple[int, int] | None:
    """(start, end) in `text` of `quote`, compared without case, diacritics or extra spaces."""
    words = fold(quote).split()
    text = text or ""
    if not words:
        return None
    folded, where = _mapped(text)
    m = re.search(r"\s+".join(map(re.escape, words)), folded)
    return _back(text, where, m.start(), m.end()) if m else None


def spans(pattern: str, text: str | None) -> list[tuple[int, int]]:
    """(start, end) in `text` of every match of `pattern`, read the way `search` reads it."""
    text = text or ""
    if has_marks(text):
        return [(m.start(), m.end()) for m in re.finditer(pattern, text, re.I) if m.end() > m.start()]
    folded, where = _mapped(text)
    return [
        _back(text, where, m.start(), m.end())
        for m in re.finditer(fold_pattern(pattern), folded, re.I)
        if m.end() > m.start()
    ]
