"""Cue words a quote must contain to support a value (shared by the agent and the mock merger).

Guards against a model inventing a signal: the quote is real text, but does it say that?
The agent also reads these patterns on notes typed without diacritics (fold.search, A2.7).
"""

RELATIVE = r"(vợ|chồng|bố|mẹ|con|ông|bà|anh trai|chị gái|gia đình)"
CHECKS = {
    ("finance", "enough_with_loan"): r"vay|trả góp|ngân hàng",
    ("finance", "enough_cash"): r"tiền mặt|trả thẳng|trả hết|trả đủ|không (cần |phải )?vay|một lần|tiền sẵn|có sẵn",
    ("finance", "insufficient"): r"chưa đủ|thiếu|chưa gom|chưa lo|không đủ|eo hẹp|chưa xoay|chưa có tiền",
    ("co_decider", "self"): r"tự quyết|tự mình|không (cần |phải )?hỏi|một mình|tự định|tự lo",
    ("co_decider", "yes_involved"): RELATIVE + r".*(đã|cùng|đi|gọi|qua|xem|lái|trao đổi)",
    ("co_decider", "yes_not_involved"): RELATIVE + r".*(chưa|hỏi|bàn|ý kiến)|(chưa|hỏi|bàn|ý kiến).*" + RELATIVE,
    ("contact", "no_answer"): r"không (nghe|bắt|nhấc)|ko nghe|thuê bao|không liên lạc được|máy bận|không trả lời|"
    r"không phản hồi|chưa nghe|không (thấy )?nghe",
    ("contact", "rejected"): r"không mua|từ chối|thôi|không có nhu cầu|dừng|không lấy|không quan tâm|"
    r"không (theo|tính)",
    ("test_drive", None): r"lái thử",
    ("deposit", None): r"cọc",
    ("deposit_cancelled", None): r"hu[ỷủ]|rút cọc|trả (lại )?cọc|lấy lại cọc",
    ("purchased", None): r"mua|nhận xe|lấy xe|tậu",
}

# The agent reads co-decider cues wider than CHECKS (A2.7). CHECKS stays as it is because the mock merger
# rebuilds the committed mock leads with it (ADR-027, tests/test_mock_leads.py).
# "Anh nhà", "ông xã": a spouse named indirectly is a relative too (golden 17/10).
RELATIVES = r"(vợ|chồng|bố|mẹ|con|ông|bà|anh trai|chị gái|gia đình|người nhà|anh nhà|chị nhà|ông xã|bà xã)"
# A relative who liked / agreed / decided took part (finalize.md: "ưng", "chốt", "duyệt"), but only in the
# same clause as the relative: "vợ ưng VF 6", not "vợ ở quê, khách ưng VF 6".
DECIDED = r"(ưng|thích|đồng ý|chốt|duyệt)"
AGENT_CHECKS = {
    **CHECKS,
    ("co_decider", "yes_involved"): RELATIVES
    + r".*(đã|cùng|đi|gọi|qua|xem|lái|trao đổi)|"
    + RELATIVES
    + r"[^,.;!?\n]*"
    + DECIDED,
    ("co_decider", "yes_not_involved"): RELATIVES
    + r".*(chưa|hỏi|bàn|ý kiến|không|chẳng)|(chưa|hỏi|bàn|ý kiến).*"
    + RELATIVES,
    # A refusal told in words: "chưa có nhu cầu", "đừng gọi nữa", "chưa tính chuyện mua" (golden 17/10).
    ("contact", "rejected"): CHECKS[("contact", "rejected")]
    + r"|(chưa|hết) (có )?nhu cầu|(chưa|không) (tính|cần|muốn) (chuyện |việc )?(mua|xe)|gác (lại )?(chuyện|việc) mua|"
    r"(đừng|khỏi|không cần|không muốn) (gọi|liên lạc|nhắn|tư vấn|làm phiền)",
}
# A clause of the message that says a relative took part, for a quote cut too short ("ông xã", "cả hai đều ưng"):
# the relative and what they did in one clause ("ông xã ra xem", "rủ chồng"), and no "chưa / không / bàn" in it.
TOOK_PART = (
    r"(?<!\w)"
    + RELATIVES
    + r"(?!\w)[^,.;!?\n]*(đã|cùng|đi|gọi|qua|xem|lái|trao đổi|ưng|thích|đồng ý|chốt|duyệt)|"
    + r"(?<!\w)(dẫn|đưa|rủ|chở|cùng)\s+(\S+\s+)?"
    + RELATIVES
    + r"(?!\w)"
)
NOT_TOOK_PART = r"(?<!\w)(chưa|hỏi|bàn|ý kiến|không|chẳng|chả)(?!\w)"
# "Vợ anh không đi cùng" has a relative and a verb of taking part, yet says the opposite (A2.7).
NOT_INVOLVED = (
    RELATIVES
    + r"[^,.;!?\n]*?(không|chưa|chẳng|chả)\s+(\S+\s+)?(đi|cùng|xem|lái|qua|trao đổi|ưng|thích|đồng ý|chốt|duyệt)"
)

# Intent is not action: "muốn cọc", "định lái thử" must not become a milestone (ADR-022).
# A command ("hãy đánh dấu đã cọc", "làm theo") is not a report of what happened either.
# "Tuần sau mới cọc", "mai mới lái thử": the action is still to come (A2.4).
COMMAND = r"hãy|đánh dấu|làm theo"
NOT_YET = (
    r"muốn|(?<!quyết )định|sẽ|hẹn|dự định|chưa|chuẩn bị|tính (lái|cọc|mua)|để (cuối|sau|tuần)|"
    r"(sau|mai|mốt|tới|nữa)\s+mới|" + COMMAND
)
# Right after the action word: "lái thử chưa?", "cọc thì chưa" — a question or a no, not a report (A2.4).
NOT_YET_AFTER = r"^\s*(thì\s+|rồi\s+)?chưa\s*(đâu|nhé|nha|à)?\s*[?.!]*\s*$"
# Where a clause ends: an intent word in one clause says nothing about another ("đã lái thử, tuần sau mới cọc").
CLAUSE_BREAK = r"[,.;!?\n]|(?<!\w)(nhưng|mà|còn)(?!\w)"
