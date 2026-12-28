import pytest

from src.scoring.barem import load_barem
from src.scoring.reasons import reason_text


def _all_codes(version: str) -> list[str]:
    fields = load_barem(version).fields
    codes = [
        f"{group}.{key}" for group in ("finance", "co_decider", "interested_models") for key in getattr(fields, group)
    ]
    codes += [f"milestones.{key}" for key in fields.milestones]
    codes += ["contact.no_answer_consecutive", "contact.rejected"]
    codes += [f"urgency.within_{rule.max}_days" for rule in load_barem(version).urgency_days]
    return [c for c in codes if not c.endswith(".unknown")]


def test_every_code_of_the_active_barem_has_wording():
    for code in _all_codes("v0"):
        assert reason_text(code)


def test_urgency_wording_follows_the_threshold():
    assert reason_text("urgency.within_45_days") == "Dự định mua trong 45 ngày tới"


def test_unknown_code_fails_loudly():
    with pytest.raises(KeyError):
        reason_text("finance.lottery_win")
