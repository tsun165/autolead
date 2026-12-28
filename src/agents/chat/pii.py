"""Mask direct identifiers before any text reaches the LLM (ADR-017). Names pass through."""

import re

PHONE = re.compile(r"(?<!\d)(?:\+?84|0)(?:[\s.\-]?\d){8,10}(?!\d)")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
CCCD = re.compile(r"(?<!\d)\d{12}(?!\d)")
PLATE = re.compile(r"\b\d{2}[A-Z]{1,2}[-\s.]?\d{3}[.\s]?\d{2}\b")

_RULES = [(EMAIL, "[EMAIL]"), (CCCD, "[CCCD]"), (PHONE, "[SĐT]"), (PLATE, "[BIỂN SỐ]")]


def mask(text: str) -> str:
    for pattern, label in _RULES:
        text = pattern.sub(label, text)
    return text


def phones(text: str) -> list[str]:
    """Phone numbers in the original text, digits only (for the duplicate check, US-03)."""
    found = []
    for match in PHONE.findall(text):
        digits = re.sub(r"\D", "", match)
        found.append("0" + digits[2:] if digits.startswith("84") else digits)
    return found
