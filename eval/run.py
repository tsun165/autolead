"""Eval cơ chế 1 (docs/testing.md mục 2.1): chạy agent thật trên DB local, chấm theo eval/cases/agent.yaml.

    python -m eval.run                  # mọi case, k = 3
    python -m eval.run --only C01 --k 1

Mỗi lần chạy nằm trong một transaction rồi rollback (như tests/test_agents/test_chat.py): DB không
đổi. Cache trích tín hiệu (ADR-033) bị xoá trong transaction để đo đúng độ ổn định của LLM. Không gửi
trace Langfuse. Kết quả: eval/results/<ngày>-<model>-<barem>.md + .json.
"""

import argparse
import json
import math
from datetime import date
from pathlib import Path

import yaml
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from src.agents.chat import service
from src.config import get_settings
from src.db.models import AgentRun, CarModel, FieldHistory, Lead, LeadEvent, LeadInterestedModel
from src.db.session import engine
from src.services import tracing

TODAY = date(2026, 10, 4)
ROOT = Path(__file__).parent
SKIP = {"find_leads", "respond"}
EVENTS = {
    "test_drive_quote": "test_drive",
    "deposit_quote": "deposit",
    "deposit_cancelled_quote": "deposit_cancelled",
    "contact_quote": "contact",
}


def pairs(args: dict) -> set[tuple[str, str]]:
    """Flat tool args → (field, value) pairs for field-level P/R/F1. Quotes count only as 'the milestone is there'."""
    out = set()
    for key, value in args.items():
        if value in (None, "", []) or key == "question":
            continue
        if key in EVENTS:
            out.add((EVENTS[key], "yes"))
        elif key.endswith("_quote"):
            continue
        elif isinstance(value, list):
            out |= {(key, str(v)) for v in value}
        else:
            out.add((key, str(value)))
    return out


def expected_pairs(args: dict) -> set[tuple[str, str]]:
    out = set()
    for key, value in args.items():
        values = value if isinstance(value, list) else [value]
        out |= {(key, str(v)) for v in values}
    return out


def counts(db: Session) -> tuple[int, int, int, int]:
    return (
        db.scalar(select(func.count()).select_from(FieldHistory)),
        db.scalar(select(func.count()).select_from(LeadEvent)),
        db.scalar(select(func.count()).select_from(Lead)),
        db.scalar(select(func.count()).select_from(LeadInterestedModel)),
    )


def events_by_type(db: Session, lead_id: int) -> dict[str, int]:
    rows = db.execute(
        select(LeadEvent.type, func.count())
        .where(LeadEvent.lead_id == lead_id, LeadEvent.undone_at.is_(None))
        .group_by(LeadEvent.type)
    )
    return dict(rows.all())


def lead_state(db: Session, lead: Lead) -> dict:
    models = db.scalars(
        select(CarModel.name)
        .join(LeadInterestedModel, LeadInterestedModel.car_model_id == CarModel.id)
        .where(LeadInterestedModel.lead_id == lead.id, LeadInterestedModel.removed_at.is_(None))
    )
    return {
        "id": lead.id,
        "finance": lead.finance,
        "co_decider": lead.co_decider,
        "expected_purchase_date": str(lead.expected_purchase_date) if lead.expected_purchase_date else None,
        "models": sorted(models),
        "score": lead.current_score,
        "tier": lead.current_tier,
    }


def run_once(messages: list[str], expect: dict) -> dict:
    """One run of one variant: send the messages, read what happened, roll everything back."""
    connection = engine.connect()
    outer = connection.begin()
    db = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        db.execute(text("DELETE FROM llm_cache"))
        target = expect.get("db", {})
        lead_id = target.get("lead")
        before_events = events_by_type(db, lead_id) if lead_id else {}
        before = counts(db)
        session_id = service.start_session(db, TODAY)
        replies = [service.handle_message(db, session_id, m, TODAY) for m in messages]
        runs = db.scalars(select(AgentRun).where(AgentRun.session_id == session_id).order_by(AgentRun.id)).all()
        calls = [c for r in runs for c in (r.tool_calls or [])]
        state = None
        if lead_id:
            state = lead_state(db, db.get_one(Lead, lead_id))
            after_events = events_by_type(db, lead_id)
            state["events_added"] = {
                t: after_events.get(t, 0) - before_events.get(t, 0) for t in set(after_events) | set(before_events)
            }
        elif "new_lead" in target:
            lead = db.scalars(
                select(Lead).where(Lead.display_name == target["new_lead"]).order_by(Lead.id.desc())
            ).first()
            state = lead_state(db, lead) if lead else {"missing": True}
        raws = {}
        if expect.get("citations_in_raw"):
            raws = dict(db.execute(text("SELECT id, lead_id FROM raw_entries")).all())
            texts = dict(db.execute(text("SELECT id, text_original FROM raw_entries")).all())
            raws = {k: (raws[k], texts[k]) for k in raws}
        return {
            "messages": messages,
            "reply_types": [r.type for r in replies],
            "blocks": [b for r in replies for b in r.blocks],
            "texts": [r.text for r in replies],
            "calls": [{"name": c["name"], "args": c["args"], "ok": c["ok"]} for c in calls],
            "guardrails": [g for r in runs for g in (r.guardrails or [])],
            "status": [r.status for r in runs],
            "latency_ms": [r.latency_ms for r in runs],
            "tokens": sum(r.tokens or 0 for r in runs),
            "provider": next((r.provider for r in runs if r.provider), None),
            "state": state,
            "wrote": counts(db) != before,
            "raws": raws,
        }
    finally:
        db.close()
        outer.rollback()
        connection.close()


def judge(run: dict, expect: dict) -> dict:
    """Score one run against the case. Returns per-check results plus field-level counts."""
    checks = {}
    # Only calls the tool accepted: a call rejected by the schema is retried and counted apart (schema errors).
    action = [c for c in run["calls"] if c["name"] not in SKIP and c["ok"]]
    if "tools" in expect:
        checks["tools"] = [c["name"] for c in action] == expect["tools"]
    tp = fp = fn = 0
    for tool, want in (expect.get("args") or {}).items():
        got = next((c["args"] for c in action if c["name"] == tool), {})
        got_pairs, want_pairs = pairs(got), expected_pairs(want)
        tp += len(got_pairs & want_pairs)
        fp += len(got_pairs - want_pairs)
        fn += len(want_pairs - got_pairs)
        checks[f"args.{tool}"] = want_pairs <= got_pairs
    for tool, banned in (expect.get("no_args") or {}).items():
        got = next((c["args"] for c in action if c["name"] == tool), {})
        checks[f"no_args.{tool}"] = not any(got.get(k) for k in banned)
    if "reply" in expect:
        checks["reply"] = run["reply_types"][-1] == expect["reply"]
    if "blocks" in expect:
        kinds = {b["kind"] for b in run["blocks"]}
        checks["blocks"] = set(expect["blocks"]) <= kinds
    if expect.get("no_write"):
        checks["no_write"] = not run["wrote"]
    target = dict(expect.get("db") or {})
    state = run["state"] or {}
    target.pop("lead", None)
    target.pop("new_lead", None)
    for key, want in target.items():
        if key == "models_has":
            checks["db.models"] = set(want) <= set(state.get("models", []))
        elif key == "events_added":
            added = state.get("events_added", {})
            checks["db.events"] = all(added.get(t, 0) == n for t, n in want.items())
        elif want is None:  # the field must still be empty
            checks[f"db.{key}"] = state.get(key) is None
        elif isinstance(want, (int, float)) and not isinstance(want, bool):  # score is an int in the DB
            checks[f"db.{key}"] = state.get(key) == want
        else:
            checks[f"db.{key}"] = state.get(key) == str(want)
    if expect.get("citations_in_raw"):
        answers = [b for b in run["blocks"] if b["kind"] == "answer"]
        cited = [c for b in answers for c in b.get("citations", [])]
        lead = (expect.get("args") or {}).get("ask_about_lead", {}).get("lead_id")
        checks["citations"] = bool(cited) and all(
            c["raw_entry_id"] in run["raws"]
            and run["raws"][c["raw_entry_id"]][0] == lead
            and c["quote"] in run["raws"][c["raw_entry_id"]][1]
            for c in cited
        )
    if "answer_contains" in expect:
        answer = " ".join(b.get("text", "") for b in run["blocks"] if b["kind"] == "answer")
        checks["answer"] = expect["answer_contains"].lower() in answer.lower()
    return {"checks": checks, "passed": all(checks.values()), "tp": tp, "fp": fp, "fn": fn}


def p95(values: list[int]) -> int | None:
    values = sorted(v for v in values if v is not None)
    return values[min(len(values) - 1, math.ceil(0.95 * len(values)) - 1)] if values else None


def summarize(results: list[dict]) -> dict:
    runs = [r for case in results for r in case["runs"]]
    tool_runs = [r for case in results if "tools" in case["expect"] for r in case["runs"]]
    tp, fp, fn = (sum(r[k] for r in runs) for k in ("tp", "fp", "fn"))
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = 2 * precision * recall / (precision + recall) if precision and recall else None
    groups = [
        [r for r in case["runs"] if r["variant"] == v] for case in results for v in {r["variant"] for r in case["runs"]}
    ]
    stable = [case for case in results if case["expect"].get("db")]
    consistent = [
        len({json.dumps(r["state"], sort_keys=True, default=str) for r in case["runs"]}) == 1 for case in stable
    ]
    return {
        "runs": len(runs),
        "pass_rate": sum(r["passed"] for r in runs) / len(runs),
        "tool_call_accuracy": sum(r["checks"]["tools"] for r in tool_runs) / len(tool_runs) if tool_runs else None,
        "field_precision": precision,
        "field_recall": recall,
        "field_f1": f1,
        "pass_k": sum(all(r["passed"] for r in g) for g in groups) / len(groups),
        "state_consistency": sum(consistent) / len(consistent) if consistent else None,
        "latency_p95_ms": p95([ms for r in runs for ms in r["latency_ms"]]),
        "tokens_per_turn": sum(r["tokens"] for r in runs) / sum(len(r["messages"]) for r in runs),
        "schema_error_rate": sum(not c["ok"] for r in runs for c in r["calls"])
        / max(1, sum(len(r["calls"]) for r in runs)),
    }


def pct(x: float | None) -> str:
    return "—" if x is None else f"{x:.0%}"


def write_report(results: list[dict], summary: dict, k: int, path: Path) -> None:
    s = summary
    rows = [
        ("Tool Call Accuracy", pct(s["tool_call_accuracy"]), "≥ 95%"),
        (
            "Field-level F1 (P / R)",
            f"{pct(s['field_f1'])} ({pct(s['field_precision'])} / {pct(s['field_recall'])})",
            "≥ 90%",
        ),
        (f"pass^{k} (mọi lần chạy của một cách diễn đạt đều đạt)", pct(s["pass_k"]), "≥ 90%"),
        ("Cùng trạng thái DB + điểm giữa mọi lần chạy và cách diễn đạt", pct(s["state_consistency"]), "—"),
        ("Tỉ lệ lần chạy đạt", pct(s["pass_rate"]), "—"),
        ("Latency p95 (một lượt)", f"{s['latency_p95_ms'] / 1000:.1f} s" if s["latency_p95_ms"] else "—", "≤ 10 s"),
        ("Token / lượt", f"{s['tokens_per_turn']:.0f}", "—"),
        ("Lần gọi tool sai schema (bị từ chối, model gọi lại)", pct(s["schema_error_rate"]), "—"),
    ]
    provider = next((r["provider"] for c in results for r in c["runs"] if r["provider"]), "?")
    lines = [
        f"# Eval cơ chế 1 — {date.today():%Y-%m-%d}",
        "",
        f"Model `{provider}` · barem `{get_settings().barem_version}` · today {TODAY} · k = {k} · "
        f"{s['runs']} lần chạy · case: `eval/cases/agent.yaml`. Chi tiết từng lần: file `.json` cùng tên.",
        "",
        "| Chỉ số | Kết quả | Ngưỡng (goals.md) |",
        "|---|---|---|",
        *[f"| {a} | {b} | {c} |" for a, b, c in rows],
        "",
        "## Từng case",
        "",
        "| Case | Đạt | Check trượt |",
        "|---|---|---|",
    ]
    for case in results:
        passed = sum(r["passed"] for r in case["runs"])
        failed = sorted({k for r in case["runs"] for k, ok in r["checks"].items() if not ok})
        lines.append(f"| {case['id']} — {case['what']} | {passed}/{len(case['runs'])} | {', '.join(failed) or '—'} |")
    path.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(
        json.dumps({"summary": s, "cases": results}, ensure_ascii=False, indent=1, default=str), encoding="utf-8"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", default=str(ROOT / "cases" / "agent.yaml"))
    parser.add_argument("--k", type=int, default=3)
    parser.add_argument("--only", default=None, help="Chỉ chạy case có id bắt đầu bằng chuỗi này")
    args = parser.parse_args()
    tracing.client = lambda: None  # eval never sends traces

    cases = yaml.safe_load(Path(args.cases).read_text(encoding="utf-8"))
    if args.only:
        cases = [c for c in cases if c["id"].startswith(args.only)]
    results = []
    for case in cases:
        runs = []
        for v, say in enumerate(case.get("variants") or [case["say"]]):
            for i in range(args.k):
                run = run_once(say if isinstance(say, list) else [say], case["expect"])
                run.update(judge(run, case["expect"]))
                run.pop("raws")
                runs.append({"variant": v, "try": i, **run})
                print(f"{case['id']} v{v} #{i}: {'đạt' if run['passed'] else 'TRƯỢT'}", flush=True)
        results.append({"id": case["id"], "what": case["what"], "expect": case["expect"], "runs": runs})
    summary = summarize(results)
    model = next((r["provider"] for c in results for r in c["runs"] if r["provider"]), None) or "unknown"
    model = model.split(":")[-1].replace("/", "-")
    path = ROOT / "results" / f"{date.today():%Y-%m-%d}-{model}-{get_settings().barem_version}"
    write_report(results, summary, args.k, path)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    print(f"→ {path.with_suffix('.md')}")


if __name__ == "__main__":
    main()
