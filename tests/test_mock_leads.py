"""The merged mock leads (ADR-027 step 4) are reproducible and keep the skeleton's facts."""

import json

from src.db.mock.gen_skeleton import OUT as SKELETON
from src.db.mock.merge_council import OUT, check_slot, merge

LEADS = json.loads(OUT.read_text(encoding="utf-8"))["leads"]
SKELETON_LEADS = json.loads(SKELETON.read_text(encoding="utf-8"))["leads"]


def test_merge_reproduces_committed_file():
    # Rerun python -m src.db.mock.merge_council after changing the skeleton or council files.
    merged, report = merge()
    assert merged == LEADS
    assert report == []


def test_facts_match_skeleton():
    strip = lambda items: [{k: v for k, v in x.items() if k != "text"} for x in items]  # noqa: E731
    for lead, skel in zip(LEADS, SKELETON_LEADS, strict=True):
        assert lead["key"] == skel["key"]
        assert lead["expected"] == skel["expected"]
        for kind in ("fields", "models", "events"):
            assert strip(lead[kind]) == strip(skel[kind])


def test_every_note_supports_its_value():
    for lead in LEADS:
        for kind in ("fields", "models", "events"):
            for item in lead[kind]:
                assert check_slot(kind, item, item["text"]) == [], (lead["key"], kind, item["text"])
        if lead["transcript"]:
            assert lead["transcript"]["text"]


DEMO_LEADS = json.loads((OUT.parent / "demo_leads.json").read_text(encoding="utf-8"))["leads"]


def test_demo_leads_support_their_values_and_do_not_clash():
    for lead in DEMO_LEADS:
        for kind in ("fields", "models", "events"):
            for item in lead[kind]:
                assert check_slot(kind, item, item["text"]) == [], (lead["key"], kind, item["text"])
    names = [x["lead"]["display_name"] for x in LEADS + DEMO_LEADS]
    phones = [x["contact"]["phone"] for x in LEADS + DEMO_LEADS if x["contact"]["phone"]]
    assert len(set(names[-len(DEMO_LEADS) :]) & set(names[: -len(DEMO_LEADS)])) == 0
    assert len(phones) == len(set(phones))
