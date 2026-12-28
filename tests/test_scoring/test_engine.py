from datetime import date, timedelta

import pytest

from src.scoring.barem import load_barem
from src.scoring.engine import LeadSignals, score

TODAY = date(2026, 10, 2)


@pytest.fixture(scope="module")
def barem():
    return load_barem("v0")


def signals(**overrides) -> LeadSignals:
    return LeadSignals(**overrides)


def in_days(days: int) -> date:
    return TODAY + timedelta(days=days)


# --- examples agreed in docs (ADR-022) ---


def test_anh_minh_warm(barem):
    s = signals(
        finance="enough_with_loan",
        co_decider="yes_not_involved",
        interested_model_count=1,
        expected_purchase_date=in_days(29),
        test_drive_done=True,
    )
    result = score(s, barem, TODAY)
    assert result.score == 54
    assert result.tier == "warm"


def test_anh_minh_hot_when_co_decider_involved(barem):
    s = signals(
        finance="enough_with_loan",
        co_decider="yes_involved",
        interested_model_count=1,
        expected_purchase_date=in_days(29),
        test_drive_done=True,
    )
    result = score(s, barem, TODAY)
    assert result.score == 71
    assert result.tier == "hot"


def test_new_lead_with_one_model_is_cold(barem):
    result = score(signals(interested_model_count=1), barem, TODAY)
    assert result.score == 10
    assert result.tier == "cold"


def test_all_unknown_scores_zero(barem):
    result = score(signals(), barem, TODAY)
    assert result.score == 0
    assert result.contributions == []


# --- field values ---


@pytest.mark.parametrize(
    ("finance", "points"),
    [("unknown", 0), ("insufficient", -10), ("enough_with_loan", 12), ("enough_cash", 15)],
)
def test_finance_points(barem, finance, points):
    result = score(signals(finance=finance, interested_model_count=3), barem, TODAY)
    assert result.score == max(0, 5 + points)


@pytest.mark.parametrize(("count", "points"), [(0, 0), (1, 10), (2, 5), (4, 5)])
def test_interested_models_points(barem, count, points):
    assert score(signals(interested_model_count=count), barem, TODAY).score == points


def test_deposit_placed_and_cancelled(barem):
    base = signals(finance="enough_cash")
    assert score(base.model_copy(update={"deposit_status": "placed"}), barem, TODAY).score == 45
    cancelled = base.model_copy(update={"deposit_status": "cancelled"})
    assert score(cancelled, barem, TODAY).score == 0  # 15 - 15


@pytest.mark.parametrize(("count", "points"), [(0, 0), (2, 0), (3, -10), (4, -10), (5, -15), (9, -15)])
def test_consecutive_no_answer(barem, count, points):
    s = signals(finance="enough_cash", deposit_status="placed", consecutive_no_answer=count)
    assert score(s, barem, TODAY).score == 45 + points


def test_last_contact_rejected(barem):
    s = signals(finance="enough_cash", deposit_status="placed", last_contact_rejected=True)
    assert score(s, barem, TODAY).score == 15


# --- urgency (ADR-019) ---


@pytest.mark.parametrize(
    ("days", "points"),
    [(0, 20), (7, 20), (8, 12), (30, 12), (31, 5), (90, 5), (91, 0)],
)
def test_urgency_boundaries(barem, days, points):
    result = score(signals(expected_purchase_date=in_days(days)), barem, TODAY)
    assert result.score == points


def test_passed_expected_date_scores_zero_and_flags(barem):
    result = score(signals(expected_purchase_date=in_days(-1)), barem, TODAY)
    assert result.score == 0
    assert "urgency.date_passed" in result.flags


# --- clamp, LLM adjustment, tiers ---


def test_score_clamped_to_100(barem):
    s = signals(
        finance="enough_cash",
        co_decider="yes_involved",
        interested_model_count=1,
        expected_purchase_date=in_days(3),
        test_drive_done=True,
        deposit_status="placed",
    )
    assert score(s, barem, TODAY).score == 100


def test_score_clamped_to_0(barem):
    s = signals(finance="insufficient", last_contact_rejected=True)
    assert score(s, barem, TODAY).score == 0


@pytest.mark.parametrize(("adjustment", "applied"), [(3, 3), (9, 5), (-9, -5)])
def test_llm_adjustment_clamped_to_k(barem, adjustment, applied):
    result = score(signals(finance="enough_cash"), barem, TODAY, llm_adjustment=adjustment)
    assert result.llm_adjustment == applied
    assert result.score == 15 + applied


@pytest.mark.parametrize(("adjustment", "tier"), [(-5, "warm"), (-4, "warm")])
def test_tier_boundaries(barem, adjustment, tier):
    # 15 cash + 30 deposit = 45 -> warm, minus up to 5 stays >= 40
    s = signals(finance="enough_cash", deposit_status="placed")
    assert score(s, barem, TODAY, llm_adjustment=adjustment).tier == tier


def test_tier_cold_below_40(barem):
    s = signals(finance="enough_cash", deposit_status="placed", consecutive_no_answer=3)
    result = score(s, barem, TODAY)  # 45 - 10 = 35
    assert (result.score, result.tier) == (35, "cold")


def test_tier_hot_at_70(barem):
    s = signals(finance="enough_with_loan", deposit_status="placed", test_drive_done=True, interested_model_count=2)
    result = score(s, barem, TODAY, llm_adjustment=-2)  # 12 + 30 + 25 + 5 - 2 = 70
    assert (result.score, result.tier) == (70, "hot")


# --- explanation ---


def test_reasons_and_barriers_ordered(barem):
    s = signals(
        finance="enough_with_loan",
        co_decider="yes_not_involved",
        interested_model_count=1,
        expected_purchase_date=in_days(29),
        test_drive_done=True,
        consecutive_no_answer=3,
    )
    result = score(s, barem, TODAY)
    assert [c.code for c in result.top_reasons(3)] == [
        "milestones.test_drive_done",
        "finance.enough_with_loan",
        "urgency.within_30_days",
    ]
    assert [c.code for c in result.top_barriers(2)] == [
        "contact.no_answer_consecutive",
        "co_decider.yes_not_involved",
    ]


def test_result_records_barem_version(barem):
    assert score(signals(), barem, TODAY).rule_version == "v0"
