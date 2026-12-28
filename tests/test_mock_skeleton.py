"""The committed lead skeleton (ADR-027 step 2) is reproducible and internally consistent."""

import json

from src.db.mock.gen_skeleton import N_HIDDEN, OUT, TIER_QUOTA, generate

DATA = json.loads(OUT.read_text(encoding="utf-8"))["leads"]


def test_generator_reproduces_committed_file():
    # Fails when the barem, the engine or the generator changed: rerun python -m src.db.mock.gen_skeleton.
    assert generate() == DATA


def test_tier_quotas_on_visible_active_leads():
    visible = [x for x in DATA if x["lead"]["status"] == "active" and not x["hidden"]]
    tiers = [x["expected"]["tier"] for x in visible]
    assert {t: tiers.count(t) for t in TIER_QUOTA} == TIER_QUOTA
    assert sum(x["hidden"] for x in DATA) == N_HIDDEN


def test_facts_are_dated_on_first_inquiry_or_an_answered_call():
    for x in DATA:
        told_on = {x["created_days_ago"]} | {e["days_ago"] for e in x["events"] if e["outcome"] == "answered"}
        for item in x["fields"] + x["models"]:
            assert item["days_ago"] in told_on, x["key"]


def test_keys_and_phones_are_unique():
    keys = [x["key"] for x in DATA]
    phones = [x["contact"]["phone"] for x in DATA if x["contact"]["phone"]]
    assert len(set(keys)) == len(keys)
    assert len(set(phones)) == len(phones)
