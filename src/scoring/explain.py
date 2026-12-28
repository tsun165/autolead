"""Explain the barem in words, never in points (ADR-014, US-07): "vì sao … lại thành điểm trừ?".

Pure functions over the barem; the direction (pushes up / pulls down) and the order within a group come
from the numbers, but only words leave this module.
"""

from src.scoring.barem import Barem
from src.scoring.reasons import reason_text

TOPICS = {
    "finance": "Tài chính",
    "co_decider": "Người cùng quyết định",
    "interested_models": "Mẫu xe quan tâm",
    "milestones": "Mốc đã xảy ra",
    "contact": "Liên lạc",
    "urgency": "Thời điểm mua",
}
# What a consultant usually misreads in each group: one sentence each.
NOTES = {
    "interested_models": "Mẫu xe thêm vào không bị trừ điểm riêng; khách chốt được một mẫu thì ưu tiên tăng lại.",
    "milestones": 'Chỉ hành động đã xảy ra mới được tính ("muốn cọc", "định lái thử" chưa tính); huỷ cọc gỡ mốc cọc.',
    "urgency": "Ngày dự kiến mua càng gần càng được ưu tiên; quá {max} ngày hoặc đã qua thì không tính.",
    "contact": "Không nghe máy nhiều lần liên tiếp hoặc khách từ chối ở lần liên lạc gần nhất làm giảm ưu tiên.",
    "finance": "Chưa rõ tài chính thì nhóm này không thay đổi ưu tiên.",
    "co_decider": "Chưa rõ ai quyết định thì nhóm này không thay đổi ưu tiên.",
}


def _items(barem: Barem, topic: str) -> list[tuple[str, int]]:
    f = barem.fields
    if topic in ("finance", "co_decider", "interested_models"):
        return [(f"{topic}.{k}", v) for k, v in getattr(f, topic).items() if v]
    if topic == "milestones":
        return [(f"milestones.{k}", v) for k, v in f.milestones.items() if v]
    if topic == "contact":
        worst = min((r.points for r in f.contact.no_answer_consecutive), default=0)
        return [("contact.no_answer_consecutive", worst), ("contact.rejected", f.contact.rejected)]
    return [(f"urgency.within_{r.max}_days", r.points) for r in barem.urgency_days]


def _note(barem: Barem, topic: str) -> str:
    longest = max((r.max for r in barem.urgency_days), default=0)
    return NOTES[topic].format(max=longest)


def explain_topic(barem: Barem, topic: str) -> str:
    """One group of the barem as words, ordered from the highest priority to the lowest."""
    items = sorted(_items(barem, topic), key=lambda x: -x[1])
    order = " > ".join(reason_text(code) for code, _ in items)
    return f"**{TOPICS[topic]}**\n- Thay đổi ưu tiên (cao → thấp): {order}\n- {_note(barem, topic)}"


def explain_contributions(contributions: list[dict], limit: int = 3) -> list[str]:
    """A lead's stored breakdown as words: the factors changing the score most, strongest first."""
    ordered = sorted(contributions, key=lambda c: -abs(c["points"]))
    return [reason_text(c["code"]) for c in ordered[:limit]]


def explain_lead_topic(barem: Barem, topic: str, contributions: list[dict], models: list[str]) -> str:
    """How one group of the barem applies to one lead ("sao anh Toàn quan tâm VF Wild lại bị giảm điểm")."""
    items = sorted(_items(barem, topic), key=lambda x: -x[1])
    codes = {code for code, _ in items}
    mine = [c for c in contributions if c["code"] in codes]
    if not mine:
        return f"nhóm {TOPICS[topic].lower()} chưa thay đổi ưu tiên (chưa có thông tin). {_note(barem, topic)}"
    current = ", ".join(f"*{reason_text(c['code'])}*" for c in mine)
    best = max(c["points"] for c in mine)
    higher = [f"*{reason_text(code)}*" for code, pts in items if pts > best]
    why = f"đang quan tâm {' và '.join(models)} nên " if topic == "interested_models" and models else ""
    if not higher:  # already the best level: the group's note would only confuse
        return f"{why}được tính là {current} — mức ưu tiên cao nhất của nhóm này."
    return f"{why}được tính là {current} — mức ưu tiên thấp hơn {', '.join(higher)}. {_note(barem, topic)}"
