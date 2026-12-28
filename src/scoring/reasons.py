"""Consultant-facing wording for engine contribution codes (US-02). No points, no weights (ADR-014).

Wording reviewed by the product owner on 16/10.
"""

import re

REASON_TEXT = {
    "finance.enough_cash": "Đủ tiền mặt để mua",
    "finance.enough_with_loan": "Đủ tài chính nếu vay",
    "finance.insufficient": "Tài chính chưa đủ",
    "co_decider.self": "Tự quyết định việc mua",
    "co_decider.yes_involved": "Người cùng quyết định đã tham gia",
    "co_decider.yes_not_involved": "Người cùng quyết định chưa tham gia",
    "interested_models.one": "Đã chọn được một mẫu xe",
    "interested_models.many": "Đang cân nhắc vài mẫu xe",
    "milestones.test_drive_done": "Đã lái thử",
    "milestones.deposit_placed": "Đã đặt cọc",
    "milestones.deposit_cancelled": "Đã huỷ cọc",
    "contact.no_answer_consecutive": "Nhiều lần liên tiếp không nghe máy",
    "contact.rejected": "Lần liên lạc gần nhất khách từ chối",
}

# Urgency codes follow the barem's day thresholds, e.g. "urgency.within_30_days".
_URGENCY = re.compile(r"urgency\.within_(\d+)_days")


def reason_text(code: str) -> str:
    if code in REASON_TEXT:
        return REASON_TEXT[code]
    match = _URGENCY.fullmatch(code)
    if match:
        return f"Dự định mua trong {match.group(1)} ngày tới"
    raise KeyError(f"No wording for contribution code {code!r}")
