"""Generate the lead skeleton for the mock dataset (ADR-027, step 2).

Distributions: docs/research/2026-10-02-mock-data-vn-market.md. Fixed seed and fixed "today",
so a rerun gives the same file. Text slots ("text": null, summary_md, transcript) are left
empty for the AI writers (step 3). Expected score/tier come from the real engine + barem v0.

Run: python -m src.db.mock.gen_skeleton
"""

import json
import math
import random
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

from src.db.models import Lead, LeadEvent, LeadInterestedModel
from src.db.signals import signals_from
from src.scoring.barem import load_barem
from src.scoring.engine import score

SEED = 20261002
TODAY = date(2026, 10, 2)
OUT = Path(__file__).parent / "leads_skeleton.json"
CATALOG = json.loads((Path(__file__).parent / "catalog.json").read_text(encoding="utf-8"))
LINEUP = [m["name"] for m in CATALOG["models"]]  # ordered small → large

# Visible active leads per tier (~15 / 30 / 55 %), plus specials added separately.
TIER_QUOTA = {"hot": 5, "warm": 11, "cold": 20}
N_HIDDEN = 2

PERSONAS = {
    # weight, age band, purpose, model weights, finance weights, co-decider weights, who
    "young": (
        0.32,
        "25-29",
        "xe đầu tiên",
        {"VF 2": 25, "VF 3": 40, "VF 5": 35},
        (30, 25, 40, 5),
        (20, 20, 30, 30),
        "bố mẹ",
    ),
    "family": (
        0.33,
        "30-39",
        "xe gia đình",
        {"VF 5": 25, "VF 6": 40, "VF 7": 35},
        (35, 10, 40, 15),
        (20, 10, 30, 40),
        "vợ/chồng",
    ),
    "senior": (
        0.18,
        "45-60",
        "nâng cấp hoặc xe thứ hai",
        {"VF 7": 20, "VF 8": 45, "VF 9": 35},
        (35, 5, 20, 40),
        (30, 45, 10, 15),
        "vợ/chồng hoặc con",
    ),
    "service": (0.10, "30-45", "chạy dịch vụ", {"VF 5": 60, "VF 6": 40}, (25, 10, 60, 5), (20, 60, 10, 10), "vợ/chồng"),
    "pickup": (
        0.07,
        "35-50",
        "bán tải đi phượt hoặc công trình",
        {"VF Wild": 100},
        (40, 5, 25, 30),
        (30, 50, 10, 10),
        "vợ/chồng",
    ),
}
FINANCE = ("unknown", "insufficient", "enough_with_loan", "enough_cash")
MODEL_GROUP = {
    "VF 2": "small",
    "VF 3": "small",
    "VF 5": "small",
    "VF 6": "mid",
    "VF 7": "mid",
    "VF 8": "large",
    "VF 9": "large",
    "VF Wild": "pickup",
}
# Target shares from the research doc; selection keeps the sample close to these.
TARGETS = {
    "model_group": {"small": 0.40, "mid": 0.35, "large": 0.18, "pickup": 0.07},
    "finance": {"unknown": 0.35, "enough_with_loan": 0.35, "enough_cash": 0.15, "insufficient": 0.15},
    "co_decider": {"self": 0.25, "yes_involved": 0.30, "yes_not_involved": 0.25, "unknown": 0.20},
    "n_models": {1: 0.60, 2: 0.30, 0: 0.10},
    "recency": {"lt3": 0.20, "3to14": 0.30, "gt14": 0.35, "none": 0.15},
    "horizon": {None: 0.40, "le30": 0.15, "31to90": 0.25, "gt90": 0.20},
    "returning": {True: 0.10, False: 0.90},
    "test_drive": {True: 0.25, False: 0.75},
    "deposit": {True: 0.10, False: 0.90},
}
POOL_SIZE = 3000
CO_DECIDER = ("unknown", "self", "yes_not_involved", "yes_involved")

MALE = [
    "Tuấn",
    "Hùng",
    "Nam",
    "Dũng",
    "Long",
    "Quân",
    "Hải",
    "Đức",
    "Thắng",
    "Khoa",
    "Phong",
    "Hiếu",
    "Trung",
    "Bình",
    "Cường",
    "Việt",
    "Tùng",
    "Kiên",
    "Huy",
    "Thành",
    "Toàn",
    "Đạt",
]
FEMALE = ["Lan", "Hương", "Trang", "Mai", "Thảo", "Ngọc", "Hoa", "Yến", "Vân", "Phương", "Nhung", "Giang"]
SAME_NAME = [("anh", "Minh"), ("anh", "Minh"), ("chị", "Hà"), ("chị", "Hà"), ("anh", "Linh"), ("chị", "Linh")]

PROVINCES_NEAR = ["Bắc Ninh", "Hưng Yên", "Ninh Bình", "Phú Thọ", "Hải Phòng", "Thái Nguyên"]
SOURCES = {"facebook": 25, "zalo": 15, "tiktok": 15, "showroom": 15, "gioi_thieu": 15, "hotline": 8, "su_kien": 7}
CONCERNS = [
    "sạc ở chung cư",
    "quãng đường về quê",
    "giá bán lại",
    "lãi suất vay",
    "thời gian giao xe",
    "màu muốn đang hết hàng",
    "so với xe xăng cùng tầm giá",
    "chi phí bảo dưỡng",
    "pin và bảo hành pin",
    "giá lăn bánh",
]
FORBIDDEN_INFO = ["nhắc thu nhập (vd. lương 25 triệu)", "nhắc tuổi, mệnh hợp màu", "nhắc nghề nghiệp của bố mẹ"]


def pick(rng: random.Random, weights: dict | tuple, values: tuple | None = None):
    if isinstance(weights, dict):
        return rng.choices(list(weights), weights=list(weights.values()))[0]
    return rng.choices(values, weights=weights)[0]


def draw_lead(rng: random.Random) -> dict:
    """One candidate lead's structured state, before names and keys."""
    persona = pick(rng, {k: v[0] for k, v in PERSONAS.items()})
    _, age, purpose, model_w, fin_w, co_w, who = PERSONAS[persona]
    returning = rng.random() < 0.11  # bought before; new cycle now (US-05)
    created = rng.randint(3, 150)

    models = []
    n_models = pick(rng, {1: 60, 2: 30, 0: 10})
    if n_models:
        first = pick(rng, model_w)
        models.append(first)
        if n_models == 2:
            i = LINEUP.index(first)
            models.append(LINEUP[i + 1] if i + 1 < len(LINEUP) and rng.random() < 0.6 else LINEUP[max(i - 1, 0)])
            models = list(dict.fromkeys(models))

    recency = pick(rng, {"lt3": 20, "3to14": 30, "gt14": 35, "none": 15})
    if recency == "none":
        created = rng.randint(0, 20)  # fresh or forgotten, never called back
    last_contact = {
        "lt3": rng.randint(0, 2),
        "3to14": rng.randint(3, 14),
        "gt14": rng.randint(15, max(16, created)),
        "none": None,
    }[recency]
    if last_contact is not None:
        created = max(created, last_contact + rng.randint(0, 30))

    events: list[dict] = []
    if returning:
        bought = rng.choice([m for m in LINEUP if m not in ("VF 2", "VF Wild")])
        events.append({"type": "purchased", "outcome": None, "days_ago": rng.randint(300, 900), "model": bought})
    if last_contact is not None:
        streak = pick(rng, {0: 70, 1: 10, 2: 10, 3: 5, 4: 3, 5: 2})
        rejected = streak == 0 and rng.random() < 0.05
        older = range(last_contact + 1, created + 1)
        k = min(len(older), rng.randint(0, 3) + streak)
        days = sorted([last_contact, *rng.sample(older, k=k)], reverse=True)  # oldest first
        outcomes = ["answered"] * len(days)
        for j in range(1, min(streak, len(days)) + 1):
            outcomes[-j] = "no_answer"
        if rejected:
            outcomes[-1] = "rejected"
        events += [{"type": "contact", "outcome": o, "days_ago": d, "model": None} for d, o in zip(days, outcomes)]
        answered = [e["days_ago"] for e in events if e.get("outcome") == "answered"]
        if answered and models and rng.random() < 0.25:
            td = rng.randint(0, max(answered))  # after the first answered call
            events.append({"type": "test_drive", "outcome": None, "days_ago": td, "model": models[0]})
            if td > 0 and rng.random() < 0.35:
                dep = rng.randint(max(td - 10, 0), td - 1)
                events.append({"type": "deposit", "outcome": None, "days_ago": dep, "model": models[0]})
                if dep > 0 and rng.random() < 0.25:
                    events.append(
                        {
                            "type": "deposit_cancelled",
                            "outcome": None,
                            "days_ago": rng.randint(0, dep - 1),
                            "model": models[0],
                        }
                    )

    fields = []
    # Facts are learned on the first inquiry (created day) or on a call the lead answered.
    told_on = [created] + [e["days_ago"] for e in events if e["outcome"] == "answered"]
    finance = pick(rng, fin_w, FINANCE)
    co_decider = pick(rng, co_w, CO_DECIDER)
    if finance != "unknown":
        fields.append({"field": "finance", "value": finance, "days_ago": rng.choice(told_on)})
    if co_decider != "unknown":
        fields.append({"field": "co_decider", "value": co_decider, "days_ago": rng.choice(told_on)})
    horizon = pick(rng, {None: 40, "le30": 15, "31to90": 25, "gt90": 20})
    if horizon:
        stated = rng.choice(told_on)
        ahead = {"le30": rng.randint(3, 30), "31to90": rng.randint(31, 90), "gt90": rng.randint(91, 240)}[horizon]
        fields.append({"field": "expected_purchase_date", "value": ahead, "days_ago": stated})

    return {
        "persona": persona,
        "age_band": age,
        "purpose": purpose,
        "co_decider_who": who if co_decider in ("yes_involved", "yes_not_involved") else None,
        "returning": returning,
        "created_days_ago": created,
        "fields": fields,
        "models": [{"name": m, "days_ago": rng.choice(told_on)} for m in models],
        "events": sorted(events, key=lambda e: -e["days_ago"]),
        "attrs": {
            "model_group": MODEL_GROUP[models[0]] if models else None,
            "finance": finance,
            "co_decider": co_decider,
            "n_models": len(models),
            "recency": recency,
            "horizon": horizon,
            "returning": returning,
            "test_drive": any(e["type"] == "test_drive" for e in events),
            "deposit": any(e["type"] == "deposit" for e in events),
        },
    }


def deviation(chosen: list[dict]) -> float:
    """Squared distance between the sample's shares and TARGETS."""
    total = 0.0
    for attr, target in TARGETS.items():
        values = [c["attrs"][attr] for c in chosen if c["attrs"][attr] is not None or attr != "model_group"]
        if not values:
            continue
        counts = Counter(values)
        total += math.fsum((counts[k] / len(values) - share) ** 2 for k, share in target.items())
    return total


def select(pool: list[dict], quota: dict[str, int]) -> list[dict]:
    """Greedy: fill each tier quota with the candidate that keeps shares closest to TARGETS."""
    want = dict(quota)
    chosen: list[dict] = []
    remaining = list(pool)
    while any(want.values()):
        options = [c for c in remaining if want[c["expected"]["tier"]]]
        best = min(options, key=lambda c: deviation([*chosen, c]))
        chosen.append(best)
        remaining.remove(best)
        want[best["expected"]["tier"]] -= 1
    return chosen


def expected(lead: dict, barem) -> dict:
    """Score with the real signal builder + engine, on in-memory rows."""
    row = Lead()
    for f in lead["fields"]:
        if f["field"] == "expected_purchase_date":
            row.expected_purchase_date = TODAY + timedelta(days=f["value"])
        else:
            setattr(row, f["field"], f["value"])
    events = [
        LeadEvent(
            type=e["type"],
            contact_outcome=e["outcome"],
            occurred_at=TODAY - timedelta(days=e["days_ago"]),
            recorded_at=datetime.combine(TODAY - timedelta(days=e["days_ago"]), datetime.min.time()),
        )
        for e in lead["events"]
    ]
    models = [LeadInterestedModel() for _ in lead["models"]]
    result = score(signals_from(row, events, models), barem, TODAY)
    return {"score": result.score, "tier": result.tier, "contributions": [c.code for c in result.contributions]}


def finish(rng: random.Random, lead: dict, salutation: str, name: str, key: str) -> dict:
    phone = f"090000{int(key[1:]):04d}"
    has_phone = rng.random() < 0.95
    return {
        "key": key,
        "lead": {
            "display_name": f"{salutation.capitalize()} {name}",
            "salutation": salutation,
            "province": "Hà Nội" if rng.random() < 0.7 else rng.choice(PROVINCES_NEAR),
            "status": "active",
        },
        "contact": {
            "phone": phone if has_phone else None,
            "zalo": phone if has_phone and rng.random() < 0.9 else None,
            "messenger": f"{name.lower()}.{key.lower()}" if rng.random() < 0.3 else None,
        },
        "hidden": False,
        "persona": {
            "type": lead["persona"],
            "age_band": lead["age_band"],
            "purpose": lead["purpose"],
            "co_decider_who": lead["co_decider_who"],
            "returning_customer": lead["returning"],
            "lead_source": pick(rng, SOURCES),
            "concerns": rng.sample(CONCERNS, k=rng.randint(1, 2)),
            "color_note": rng.choice([None, None, "thích một màu cụ thể", "màu nào cũng được", "ghét màu tối"]),
            "forbidden_info": rng.choice(FORBIDDEN_INFO) if rng.random() < 0.12 else None,
        },
        "created_days_ago": lead["created_days_ago"],
        "fields": [{**f, "text": None} for f in lead["fields"]],
        "models": [{**m, "text": None} for m in lead["models"]],
        "events": [{**e, "text": None} for e in lead["events"]],
        "summary_md": None,
        "transcript": None,
        "expected": lead["expected"],
    }


def generate() -> list[dict]:
    rng = random.Random(SEED)
    barem = load_barem("v0")
    quota = dict(TIER_QUOTA)
    quota["cold"] += N_HIDDEN
    pool = [draw_lead(rng) for _ in range(POOL_SIZE)]
    for lead in pool:
        lead["expected"] = expected(lead, barem)
    picked = select(pool, quota)

    # Ids follow creation order, oldest first, like an autoincrement column.
    picked.sort(key=lambda lead: -lead["created_days_ago"])
    salutations = ["anh" if rng.random() < 0.65 else "chị" for _ in picked]
    same_name_slots = rng.sample(range(len(picked)), k=len(SAME_NAME))
    names_pool = {"anh": rng.sample(MALE, len(MALE)), "chị": rng.sample(FEMALE, len(FEMALE))}
    leads = []
    for i, lead in enumerate(picked):
        if i in same_name_slots:
            salutation, name = SAME_NAME[same_name_slots.index(i)]
        else:
            salutation = salutations[i]
            name = names_pool[salutation].pop() if names_pool[salutation] else rng.choice(MALE)
        leads.append(finish(rng, lead, salutation, name, f"L{i + 1:02d}"))

    # Hide two cold leads (consultant asked to "delete" them, ADR-020).
    for lead in rng.sample([x for x in leads if x["expected"]["tier"] == "cold"], k=N_HIDDEN):
        lead["hidden"] = True

    # Two invalid leads: a duplicate of an existing one, and spam (US-05).
    dup_of = rng.choice([x for x in leads if not x["hidden"]])
    for key, spec in ((f"L{len(leads) + 1:02d}", "dup"), (f"L{len(leads) + 2:02d}", "spam")):
        leads.append(
            {
                "key": key,
                "lead": {
                    "display_name": dup_of["lead"]["display_name"] if spec == "dup" else "Test",
                    "salutation": dup_of["lead"]["salutation"] if spec == "dup" else "anh",
                    "province": None,
                    "status": "invalid",
                },
                "contact": {"phone": None, "zalo": None, "messenger": None},
                "hidden": False,
                "persona": {"invalid_reason": f"trùng {dup_of['key']}" if spec == "dup" else "rác: số ảo, tin spam"},
                "created_days_ago": rng.randint(0, 60),
                "fields": [],
                "models": [],
                "events": [],
                "summary_md": None,
                "transcript": None,
                "expected": None,
            }
        )

    # About 15 leads get one transcript (Zalo chat ~60%, call ~40%), placed at a contact the lead answered.
    with_contact = [x for x in leads if any(e["outcome"] == "answered" for e in x["events"])]
    for lead in rng.sample(with_contact, k=min(15, len(with_contact))):
        answered = [e["days_ago"] for e in lead["events"] if e["outcome"] == "answered"]
        lead["transcript"] = {
            "kind": "zalo" if rng.random() < 0.6 else "call",
            "days_ago": rng.choice(answered),
            "text": None,
        }
    return leads


def stats(leads: list[dict]) -> dict:
    active = [x for x in leads if x["lead"]["status"] == "active" and not x["hidden"]]
    field = lambda name: Counter(  # noqa: E731
        next((f["value"] for f in x["fields"] if f["field"] == name), "unknown") for x in active
    )
    return {
        "total": len(leads),
        "visible_active": len(active),
        "tier": Counter(x["expected"]["tier"] for x in active),
        "finance": field("finance"),
        "co_decider": field("co_decider"),
        "n_models": Counter(len(x["models"]) for x in active),
        "models": Counter(m["name"] for x in active for m in x["models"]),
        "test_drive": sum(any(e["type"] == "test_drive" for e in x["events"]) for x in active),
        "deposit": sum(any(e["type"] == "deposit" for e in x["events"]) for x in active),
        "returning": sum(x["persona"]["returning_customer"] for x in active),
        "province_hn": sum(x["lead"]["province"] == "Hà Nội" for x in active),
        "transcripts": sum(x["transcript"] is not None for x in leads),
    }


def main() -> None:
    leads = generate()
    OUT.write_text(
        json.dumps({"today": TODAY.isoformat(), "seed": SEED, "leads": leads}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    for k, v in stats(leads).items():
        print(f"{k}: {dict(v) if isinstance(v, Counter) else v}")


if __name__ == "__main__":
    main()
