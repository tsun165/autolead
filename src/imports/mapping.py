"""Column headers → AutoLead fields, by a dictionary of names (ADR-045, 0 token)."""

import re
import unicodedata

# Identity fields go to `lead_contacts` and never into the RAW text (ADR-017).
IDENTITY = ("full_name", "phone", "zalo", "messenger", "zalo_messenger")
FIELDS = (*IDENTITY, "province", "models", "version_color", "payment", "expected_purchase", "status_text",
          "last_contact_date", "last_contact_result", "notes", "extra", "skip")  # fmt: skip

# Compared after `key()`: no accents, lower case, punctuation as spaces.
SYNONYMS: dict[str, tuple[str, ...]] = {
    "full_name": ("ho va ten", "ho ten", "ten khach hang", "ten khach", "khach hang", "kh", "ten", "customer name"),
    "phone": ("so dien thoai", "sdt", "dien thoai", "di dong", "so di dong", "phone", "mobile", "sdt khach"),
    "zalo": ("zalo", "nick zalo"),
    "messenger": ("facebook", "messenger", "link facebook", "fb"),
    "zalo_messenger": ("zalo facebook", "zalo fb", "zalo messenger", "kenh chat"),
    "province": ("tinh thanh", "tinh thanh pho", "tinh", "thanh pho", "khu vuc", "dia chi"),
    "models": ("dong xe quan tam", "mau xe quan tam", "xe quan tam", "dong xe", "mau xe", "model"),
    "version_color": ("phien ban mau sac", "phien ban", "mau sac", "mau xe mong muon"),
    "payment": ("hinh thuc mua", "hinh thuc thanh toan", "thanh toan", "tai chinh"),
    "expected_purchase": ("thoi gian du kien mua", "du kien mua", "thoi gian mua", "ke hoach lay xe"),
    "status_text": ("trang thai", "tien do", "giai doan"),
    "last_contact_date": ("ngay lien he gan nhat", "ngay lien he", "lien he gan nhat", "ngay goi"),
    "last_contact_result": ("ket qua lien he", "ket qua goi", "ket qua", "phan hoi"),
    "notes": ("ghi chu chi tiet", "ghi chu", "tinh hinh", "nhat ky trao doi", "mo ta", "notes"),
    # Not about the customer: row numbers, list prices (already in the catalog), the consultant's own data.
    "skip": (
        "stt",
        "so thu tu",
        "gia niem yet",
        "gia",
        "tvv phu trach",
        "nhan vien phu trach",
        "sale phu trach",
        "sdt tvv",
        "tvv",
        "nguoi phu trach",
    ),
}
_BY_KEY = {name: field for field, names in SYNONYMS.items() for name in names}


def key(text: object) -> str:
    """ "Tỉnh/Thành" → "tinh thanh"; "SĐT" → "sdt"."""
    plain = unicodedata.normalize("NFD", str(text or "")).replace("đ", "d").replace("Đ", "D")
    plain = "".join(c for c in plain if unicodedata.category(c) != "Mn").lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", plain).split())


def match(header: str) -> tuple[str, bool]:
    """(field, matched). An unknown header goes into the note ("extra") until the consultant answers."""
    field = _BY_KEY.get(key(header))
    return (field, True) if field else ("extra", False)


def header_score(cells: list[object]) -> int:
    """How many cells of a row look like known headers; the header row has the most."""
    return sum(1 for c in cells if key(c) in _BY_KEY)
