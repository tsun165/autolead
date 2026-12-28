"""eval/run.py judge(): DB expectations compare null and numbers by value, not as strings."""

from eval.run import judge


def _run(state: dict) -> dict:
    return {"calls": [], "reply_types": ["write"], "blocks": [], "wrote": True, "state": state}


def test_null_expectation_passes_when_the_field_is_empty():
    checks = judge(_run({"finance": None}), {"db": {"lead": 9, "finance": None}})["checks"]
    assert checks["db.finance"] is True


def test_null_expectation_fails_when_the_field_is_set():
    checks = judge(_run({"finance": "enough_cash"}), {"db": {"lead": 9, "finance": None}})["checks"]
    assert checks["db.finance"] is False


def test_numeric_expectation_compares_by_value():
    checks = judge(_run({"score": 64, "tier": "warm"}), {"db": {"lead": 9, "score": 64, "tier": "warm"}})["checks"]
    assert checks["db.score"] is True
    assert checks["db.tier"] is True
