"""Milestone day read by code from the clause around its quote (chat.md: ngày xảy ra tách khỏi ngày ghi)."""

from datetime import date

import pytest

from src.agents.chat.claims import check_claims
from src.agents.chat.dates import occurred_on

TODAY = date(2026, 10, 9)  # a Friday


@pytest.mark.parametrize(
    ("message", "quote", "expected"),
    [
        ("08/10: anh An lái thử VF6 cùng vợ", "lái thử VF6", date(2026, 10, 8)),
        ("hôm thứ Bảy anh Minh đã lái thử VF 8", "đã lái thử VF 8", date(2026, 10, 3)),
        ("thứ 7 tuần trước chị Lan đã cọc VF 3", "đã cọc VF 3", date(2026, 10, 3)),
        ("chủ nhật vừa rồi đã cọc", "đã cọc", date(2026, 10, 4)),
        ("hôm qua gọi không nghe máy", "không nghe máy", date(2026, 10, 8)),
        ("hôm kia anh lái thử", "lái thử", date(2026, 10, 7)),
        ("3 ngày trước đã lái thử", "đã lái thử", date(2026, 10, 6)),
        ("28/12 đã cọc", "đã cọc", date(2025, 12, 28)),  # no year and later than today: last year
        ("30/09/2026 lái thử VF9 tại showroom", "lái thử VF9", date(2026, 9, 30)),
    ],
)
def test_reads_the_day_it_happened(message, quote, expected):
    assert occurred_on(message, quote, TODAY) == expected


@pytest.mark.parametrize(
    ("message", "quote", "expected"),
    [
        ("hom qua goi khong nghe may", "khong nghe may", date(2026, 10, 8)),
        ("thu 7 tuan truoc chi Lan da coc VF 3", "da coc VF 3", date(2026, 10, 3)),
        ("hom kia anh lai thu", "lai thu", date(2026, 10, 7)),
    ],
)
def test_a_note_typed_without_diacritics_is_read_too(message, quote, expected):  # ADR-048
    assert occurred_on(message, quote, TODAY) == expected


@pytest.mark.parametrize(
    ("message", "quote"),
    [
        ("đã cọc 15 triệu, hẹn giao xe 20/10", "đã cọc 15 triệu"),  # 20/10 is ahead: not when the deposit was
        ("anh An đã lái thử VF 6", "đã lái thử VF 6"),  # no date said: the caller keeps the day written
        ("02/10 gọi tư vấn lần đầu. Anh An đã lái thử VF 6", "đã lái thử VF 6"),  # the date is in another clause
    ],
)
def test_no_day_without_a_past_date_in_the_same_clause(message, quote):
    assert occurred_on(message, quote, TODAY) is None


def test_nearest_date_to_the_quote_wins():
    message = "05/10 hẹn lái thử, 08/10 đã lái thử VF 6"
    assert occurred_on(message, "08/10 đã lái thử VF 6", TODAY) == date(2026, 10, 8)


def test_check_claims_puts_the_day_on_each_event():
    data = {"events": [{"type": "test_drive", "quote": "đã lái thử VF 6", "model": "VF 6"}]}
    claims = check_claims(data, "hôm thứ Bảy anh An đã lái thử VF 6", TODAY, ["VF 6"])
    assert claims.events[0].day == date(2026, 10, 3)
