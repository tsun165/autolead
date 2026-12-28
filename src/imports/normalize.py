"""Clean single cell values. Each function returns the value plus a warning when it changed something."""

import re
from datetime import date, datetime, timedelta

from src.agents.chat.claims import mentions

EXCEL_EPOCH = date(1899, 12, 30)


def text(value: object) -> str:
    """How a cell reads in the RAW note: dates as dd/mm/yyyy, the rest as written."""
    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, date):
        return f"{value:%d/%m/%Y}"
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return " ".join(str(value).split())


def name(value: object) -> tuple[str, str | None]:
    """ "  Trần Thị Bình " → "Trần Thị Bình"; "LÊ HOÀNG LONG" → "Lê Hoàng Long"."""
    clean = text(value)
    if clean.isupper():
        return clean.title(), "Đổi họ tên viết hoa toàn bộ"
    return clean, None


def phone(value: object) -> tuple[str | None, str | None]:
    """ "0911.000.002", 911000003 (Excel ate the 0), "+84 911 000 001" → "09110000xx"."""
    digits = re.sub(r"\D", "", text(value))
    if digits.startswith("84") and len(digits) == 11:
        digits = "0" + digits[2:]
    if len(digits) == 9 and digits[0] in "35789":
        return "0" + digits, "Thêm số 0 đầu SĐT"
    if len(digits) == 10 and digits.startswith("0"):
        return digits, None
    return None, f"SĐT không hợp lệ: {text(value)}"


def social(value: object) -> tuple[dict[str, str], str | None]:
    """One "Zalo / Facebook" cell → {"zalo": phone} or {"messenger": link}."""
    raw = text(value)
    if re.search(r"(facebook\.com|fb\.com|m\.me)/", raw, re.I):
        return {"messenger": raw}, None
    number, _ = phone(raw)
    if number:
        return {"zalo": number}, None
    return {}, f"Không rõ kênh chat: {raw}"


def day(value: object, month_first: bool = False) -> tuple[date | None, str | None]:
    """A date cell: a real date, an Excel serial number, or text like 6/10/2026 or 2026-10-07 (day first)."""
    if isinstance(value, datetime):
        return value.date(), None
    if isinstance(value, date):
        return value, None
    if isinstance(value, int | float) and 20000 < value < 80000:
        return EXCEL_EPOCH + timedelta(days=int(value)), "Đổi số ngày của Excel sang ngày"
    raw = text(value)
    if m := re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", raw):
        y, mo, d = map(int, m.groups())
    elif m := re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})", raw):
        d, mo, y = map(int, m.groups())
        if month_first:
            d, mo = mo, d
    else:
        return None, f"Không đọc được ngày: {raw}"
    try:
        return date(y, mo, d), None
    except ValueError:
        return None, f"Không đọc được ngày: {raw}"


def month_first_only(value: object) -> bool:
    """True when a d/m/y text date only makes sense month first (10/25/2026)."""
    m = re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})", text(value))
    return bool(m) and int(m.group(2)) > 12 >= int(m.group(1))


def models(value: object, catalog: list[str]) -> tuple[list[str], str | None]:
    """ "vf3" → ["VF 3"]; "VF 8 / VF 9" → ["VF 8", "VF 9"]; unknown names come back as a warning."""
    raw = text(value)
    found = list(dict.fromkeys(name for name, _, _ in mentions(raw, catalog)))
    leftover = raw
    for name_ in found:
        leftover = re.sub(r"\s*".join(map(re.escape, name_.split())), "", leftover, flags=re.I)
    leftover = re.sub(r"[\s,/;&+]|\bvà\b", "", leftover, flags=re.I)
    return found, (f"Không khớp danh mục: {raw}" if leftover or not found else None)


def salutation(full_name: str, notes: str) -> str | None:
    """ "anh" / "chị" when the notes call the customer by it ("anh An lái thử"), else None (ask; ADR-003)."""
    given = full_name.split()[-1] if full_name.split() else ""
    found = {m.group(1).lower() for m in re.finditer(rf"\b(anh|chị)\s+{re.escape(given)}\b", notes, re.I)}
    return found.pop() if len(found) == 1 else None
