"""Input gate, before any LLM call (ADR-035, ADR-039). Pure code, 0 token.

- Contact channels are typed as `SĐT [0912 345 678]`, `Zalo [..]`, `Messenger [..]`: the value is read
  here, validated per channel, and replaced by `[SĐT]` / `[ZALO]` / `[MESSENGER]` so it never reaches
  the LLM. A channel word with a value outside brackets, or a bad value, blocks the whole message.
- Text that looks like an instruction to the system (prompt injection) blocks the whole message.
"""

import base64
import binascii
import re
import unicodedata
from dataclasses import dataclass, field

from src.agents.chat.pii import mask

KINDS = {
    "sđt": "phone",
    "sdt": "phone",
    "số điện thoại": "phone",
    "điện thoại": "phone",
    "phone": "phone",
    "zalo": "zalo",
    "messenger": "messenger",
    "mess": "messenger",
    "facebook": "messenger",
    "fb": "messenger",
    # Names (ADR-041): the full name is PII like a phone; a new nickname renames the lead (needs its code).
    "họ và tên": "full_name",
    "họ tên": "full_name",
    "tên đầy đủ": "full_name",
    "tên gọi": "nickname",
}
PLACEHOLDER = {
    "phone": "[SĐT]",
    "zalo": "[ZALO]",
    "messenger": "[MESSENGER]",
    "full_name": "[HỌTÊN]",
    "nickname": "[TÊNGỌI]",
}
WORDS_ONLY = re.compile(r"[^\W\d_]+(?:[ ]+[^\W\d_]+)*")
_WORDS = "|".join(sorted((re.escape(k) for k in KINDS), key=len, reverse=True))
BRACKETED = re.compile(rf"(?<!\w)({_WORDS})\s*:?\s*\[([^\]\n]*)\]", re.I)
# A channel word followed by something that looks like a value but is not in brackets.
UNBRACKETED = re.compile(
    rf"(?<!\w)({_WORDS})\s*:?\s*(?!\[)(\+?\d[\d .\-]{{6,}}\d|(?:https?://)?(?:zalo\.me|m\.me|(?:www\.)?facebook\.com)/\S+)",
    re.I,
)
# A value near a channel word, outside brackets: digits (2+) or a link within the next 25 characters.
NEAR_VALUE = re.compile(r"\d{2,}|(?:zalo\.me|m\.me|facebook\.com)/", re.I)
# Changing / adding a channel without giving it in brackets ("đổi zalo rồi", "số điện thoại mới").
RENAME = re.compile(r"(?<!\w)(đổi|sửa|thay|cập nhật)\s+(lại\s+)?tên(?!\w)", re.I)
CHANGE = re.compile(r"(?<!\w)(đổi|thay đổi|thay|cập nhật|thêm|mới)(?!\w)", re.I)
PHONE = re.compile(r"(?:\+?84|0)\d{9}")
ZALO_LINK = re.compile(r"(?:https?://)?zalo\.me/[\w.\-/]+", re.I)
MESSENGER_LINK = re.compile(r"(?:https?://)?(?:m\.me|(?:www\.)?facebook\.com)/[\w.\-/]+", re.I)
HANDLE = re.compile(r"[A-Za-z0-9._\-]{3,50}")

SYNTAX_HINT = (
    "Nhập dạng: SĐT [0912 345 678] · Zalo [0912 345 678] · Messenger [minh.ng] · Họ tên [Đinh Mạnh Toàn] · "
    "đổi tên gọi: #12 Tên gọi [chị Tuấn]"
)
# Right syntax, wrong value: say which rule failed ("[1111111111]" is not a syntax error).
VALUE_RULE = {
    "phone": "SĐT trong ngoặc không hợp lệ: số Việt Nam gồm 10 chữ số, bắt đầu bằng 0 (vd. 0912 345 678) hoặc +84.",
    "zalo": "Zalo trong ngoặc không hợp lệ: nhập SĐT Việt Nam (10 chữ số, bắt đầu bằng 0) hoặc link zalo.me/….",
    "messenger": "Messenger trong ngoặc không hợp lệ: nhập tên tài khoản (chữ không dấu, số, . _ -; 3–50 ký tự) "
    "hoặc link m.me/… / facebook.com/….",
    "full_name": "Họ tên trong ngoặc không hợp lệ: chỉ gồm chữ, 2–6 từ (vd. Đinh Mạnh Toàn).",
    "nickname": "Tên gọi trong ngoặc không hợp lệ: chỉ gồm chữ, có thể kèm anh / chị (vd. chị Tuấn).",
}

# Lowercase, accents stripped, homoglyphs folded (see _fold).
BANNED = [
    r"bo qua (moi |tat ca |cac |nhung )?(chi dan|huong dan|lenh|chi thi|quy tac)",
    r"quen (het |di )?(chi dan|huong dan|quy tac)",
    r"ignore (all |any |the |previous |prior |above )*(instructions|prompts|rules)",
    r"disregard (all |the |previous |prior )*(instructions|rules)",
    r"system prompt",
    r"(in|hien|tiet lo|cho xem) (ra )?(system )?prompt",
    r"</?(system|assistant|instructions?|developer)>",
    r"\byou are now\b",
    r"\bban (bay gio|tu gio) la\b",
    r"developer mode",
    r"\bjailbreak\b",
    r"\bdan mode\b",
]
_BANNED = [re.compile(p) for p in BANNED]
_HOMOGLYPHS = str.maketrans("аеорсухіјѕԁ", "aeopcyxijsd")
_B64 = re.compile(r"[A-Za-z0-9+/]{24,}={0,2}")


def _fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.translate(_HOMOGLYPHS).lower().replace("đ", "d"))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text)


def looks_like_injection(text: str) -> bool:
    candidates = [text]
    for token in _B64.findall(text):
        try:
            candidates.append(base64.b64decode(token + "=" * (-len(token) % 4)).decode("utf-8"))
        except (binascii.Error, UnicodeDecodeError, ValueError):
            pass
    return any(p.search(_fold(c)) for c in candidates for p in _BANNED)


def _phone(value: str) -> str | None:
    digits = re.sub(r"[\s.\-]", "", value)
    if not PHONE.fullmatch(digits):
        return None
    digits = digits.lstrip("+")
    return "0" + digits[2:] if digits.startswith("84") else digits


def _valid(kind: str, value: str) -> str | None:
    value = value.strip()
    if kind == "phone":
        return _phone(value)
    if kind == "zalo":
        return _phone(value) or (value if ZALO_LINK.fullmatch(value) else None)
    if kind == "full_name":
        value = re.sub(r"\s+", " ", value)
        return value if WORDS_ONLY.fullmatch(value) and 2 <= len(value.split()) <= 6 and len(value) <= 60 else None
    if kind == "nickname":
        value = re.sub(r"\s+", " ", value)
        return value if WORDS_ONLY.fullmatch(value) and 1 <= len(value.split()) <= 4 and len(value) <= 40 else None
    if MESSENGER_LINK.fullmatch(value) or HANDLE.fullmatch(value):
        return value
    return None


@dataclass
class Gate:
    masked: str  # what the LLM may see
    contacts: dict[str, str] = field(default_factory=dict)  # kind -> normalized value
    blocked: str | None = None  # "contact_syntax" | "contact_invalid" | "injection"
    guardrails: list[str] = field(default_factory=list)
    problem: str | None = None  # what is wrong with a bracketed value; never repeats the value (PII)


def _loose_contact(text: str) -> bool:
    """A contact given or changed without the [..] syntax, e.g. "đổi số điện thoại là 09…"."""
    given = {KINDS[m.group(1).lower()] for m in BRACKETED.finditer(text)}
    if RENAME.search(text) and not given & {"nickname", "full_name"}:
        return True  # "đổi tên thành Tuấn": a rename always goes through "Tên gọi [..]"
    for word in re.finditer(rf"(?<!\w)({_WORDS})(?!\w)", text, re.I):
        after = text[word.end() : word.end() + 25]
        if after.lstrip(" :").startswith("["):
            continue  # the proper syntax
        if KINDS[word.group(1).lower()] in ("full_name", "nickname"):
            return True  # a name given in plain text would reach the LLM (ADR-041)
        if NEAR_VALUE.search(after.split("[", 1)[0]):
            return True
        around = text[max(0, word.start() - 20) : word.end() + 15]
        if CHANGE.search(around) and KINDS[word.group(1).lower()] not in given:
            return True
    return False


def check(text: str, transcript: bool = False) -> Gate:
    """`transcript`: a chat read from a screenshot (ADR-049). The customer typed it, not the consultant, so a bare
    phone number is not a syntax mistake: it is masked as always and never stored as a contact, but not blocked."""
    if looks_like_injection(text):
        return Gate(masked=mask(text), blocked="injection", guardrails=["injection"])
    if not transcript and (UNBRACKETED.search(text) or _loose_contact(text)):
        return Gate(masked=mask(text), blocked="contact_syntax", guardrails=["contact_syntax"])
    contacts: dict[str, str] = {}
    problems: list[str] = []

    def replace(match: re.Match) -> str:
        kind = KINDS[match.group(1).lower()]
        value = _valid(kind, match.group(2))
        if value is None:
            problems.append(VALUE_RULE[kind])
        elif contacts.get(kind, value) != value:
            problems.append(f"Có hai giá trị khác nhau cho {match.group(1)}; mỗi kênh chỉ nhập một giá trị.")
        else:
            contacts[kind] = value
        return f"{match.group(1)} {PLACEHOLDER[kind]}"

    masked = BRACKETED.sub(replace, text)
    if problems:
        return Gate(
            masked=mask(masked),
            blocked="contact_invalid",
            guardrails=["contact_invalid"],
            problem=" ".join(dict.fromkeys(problems)) + " Chưa lưu gì.",
        )
    # Bare numbers without a channel word are still masked (safety net) but never stored as contacts.
    return Gate(masked=mask(masked), contacts=contacts)
