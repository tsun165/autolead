r"""Runner cho golden set, dùng lại phần chấm của eval/run.py và thêm những gì golden cần. Chạy từ gốc repo P-102:

    DATABASE_URL=postgresql+psycopg://p102:p102dev@localhost:5433/p102 PYTHONPATH=$PWD \
    [CALL_LOG=<prefix>-calls.jsonl] [FPT_MODEL=DeepSeek-V4-Flash] \
    .venv/Scripts/python <golden>/tools/run_golden.py --cases <golden>/test.yaml --k 3 --out <golden>/ket-qua/<prefix>

Thêm so với eval/run.py (không sửa code repo; chỉ bọc hàm lúc chạy):
- Ngày "hôm nay" theo từng case (`hom_nay`) và theo từng tin (`steps: [{hom_nay, say, huong_diem, nut}]`); đổi ngày thì
  mở phiên chat mới, như tư vấn viên mở app vào hôm khác.
- `db` so được giá trị trống (`finance: null`) và số (`score: 59`).
- Điều tư vấn viên thấy (`tu_van_vien_thay`): `huong_diem` (tang / giam / giu, so điểm trước và sau lượt), `nut`
  (khong / xac_nhan / chon_khach), `tom_tat_moi` (true / false). Khoá cấp case áp cho tin cuối; khoá trong một bước
  áp cho bước đó.
- `kiem_them`: `ngay_moc` (ngày xảy ra của mốc mới, A2.1), `khoi_buoc` ({số bước: [loại khối]}), `tom_tat_khong_co`
  (chuỗi không được có trong dòng tóm tắt mới), `tom_tat_co` (chuỗi phải còn trong dòng tóm tắt mới, vd. tỉnh, màu
  muốn). Hai khoá này so trên chữ đã bỏ dấu ("Thanh Hoá" khớp "Thanh Hóa").
- Tắt cache JSON (cache này đọc, ghi qua kết nối riêng nên lệnh xoá trong transaction của runner không chạm tới).
- Ghi log từng lời gọi LLM nếu đặt CALL_LOG (cùng định dạng với pilot/eval/run_timed.py, để report.py tách độ trễ).
  Từ 15/10 log ghi thêm TTFT (ADR-047): mỗi lời gọi có `ttft_ms` (token đầu, kể cả token suy luận, tính từ lúc lời gọi
  trả lời bắt đầu), `answer_ms` (token trả lời đầu: nội dung hoặc tool call) và `stream_ms` (lời gọi đó, tới token
  cuối); mỗi lượt có `ttft_ms` (từ lúc nhận tin tới token đầu của lời gọi AI đầu).
- Từ 09/10, để so model công bằng: `args` gộp mọi lời gọi được chấp nhận của tool (eval/run.py chỉ lấy lời gọi đầu,
  thiệt cho model tách một ghi chú thành hai lời gọi); thêm phép kiểm `tools_kq` và kết quả `dat_ket_qua` (đạt theo kết
  quả, xem cham_ket_qua.py); `--cases` nhận nhiều file (vd. dev.yaml và eval/cases/agent.yaml); kiểm đủ key trước khi
  chạy.
- Từ 17/10, cho judge (ADR-051): mỗi bước có `judge` — câu trả lời tra cứu kèm RAW của khách được hỏi, dòng tóm tắt
  mới kèm tóm tắt cũ của khách đó; chấm bằng `judge_llm.py`.

Kết quả: <out>.json cùng định dạng với eval/run.py, chấm tiếp bằng report.py. Không in key.
"""

import argparse
import json
import os
import sys
import time
import unicodedata
from datetime import date
from pathlib import Path

import yaml
from langchain_core.messages import message_chunk_to_message

from src.config import get_settings

# Key FPT ở FPT_API_KEY, key OpenAI ở OPENAI_API_KEY (từ 09/10). Không tự chép key giữa hai biến: key FPT và key OpenAI
# đều bắt đầu bằng "sk-", không phân biệt được; thiếu key của model đang chạy thì main() dừng và báo.
s = get_settings()

from sqlalchemy import select, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from eval import run as base  # noqa: E402
from src.agents.chat import cache as real_cache  # noqa: E402
from src.agents.chat import llm_json, service  # noqa: E402
from src.agents.chat.pii import mask  # noqa: E402
from src.agents.chat.replies import SOURCE_LABEL  # noqa: E402
from src.db.models import AgentRun, Lead, LeadEvent, RawEntry  # noqa: E402
from src.db.session import engine  # noqa: E402
from src.services import llm as gateway  # noqa: E402
from src.services import tracing  # noqa: E402

from cham_ket_qua import dat_ket_qua, tools_ket_qua  # noqa: E402  (cùng thư mục tools/)

DEFAULT_DAY = date(2026, 10, 4)
SELF_KEYS = {"lead", "new_lead", "models_has", "events_added"}


# ---------- tắt cache JSON, ghi log lời gọi ----------


class _NoJsonCache:
    make_key = staticmethod(real_cache.make_key)

    @staticmethod
    def get(db, key):
        return None

    @staticmethod
    def put(db, key, kind, value, message_id=None):
        return None


llm_json.cache = _NoJsonCache()
LOG = open(os.environ["CALL_LOG"], "w", encoding="utf-8") if os.environ.get("CALL_LOG") else None
cur = {"run": -1, "turn": -1}


def emit(**kw) -> None:
    if LOG:
        LOG.write(json.dumps(kw, ensure_ascii=False, default=str) + "\n")
        LOG.flush()


answer_gap: dict = {}  # lời gọi vừa xong: giây từ token đầu tới token trả lời đầu


def timed_stream(bound, messages: list, config: dict):
    """Chép gateway._stream, ghi thêm lúc có token trả lời đầu (nội dung hoặc tool call). Token suy luận của gpt-oss tới
    trước, trong chunk rỗng (langchain-openai không tách `reasoning_content`), nên TTFT của gateway gồm cả suy luận."""
    total, first, answer = None, None, None
    for chunk in bound.stream(messages, config=config):
        now = time.monotonic()
        first = first or now
        if answer is None and (chunk.content or chunk.tool_call_chunks):
            answer = now
        total = chunk if total is None else total + chunk
    if total is None:
        raise RuntimeError("empty stream")
    answer_gap["s"] = None if answer is None else answer - first
    return message_chunk_to_message(total), first


gateway._stream = timed_stream
_invoke = gateway.invoke


def timed_invoke(role, messages, tools=None, max_tokens=2000):
    t0 = time.monotonic()
    answer_gap.clear()
    try:
        result = _invoke(role, messages, tools=tools, max_tokens=max_tokens)
    except Exception as error:
        emit(kind="call", run=cur["run"], turn=cur["turn"], role=role, ms=int((time.monotonic() - t0) * 1000),
             failed=type(error).__name__)
        raise
    msg = result.message
    meta = getattr(msg, "response_metadata", None) or {}
    gap = answer_gap.get("s")
    emit(kind="call", run=cur["run"], turn=cur["turn"], role=role, ms=int((time.monotonic() - t0) * 1000),
         provider=result.provider, errors=result.errors, usage=getattr(msg, "usage_metadata", None),
         finish=meta.get("finish_reason"), tool_calls=[c["name"] for c in (getattr(msg, "tool_calls", None) or [])],
         content_chars=len(msg.content) if isinstance(msg.content, str) else None,
         ttft_ms=result.ttft_ms, answer_ms=None if gap is None else result.ttft_ms + round(gap * 1000),
         stream_ms=result.ms)
    return result


gateway.invoke = timed_invoke


# ---------- chạy một lần ----------


def lead_of(case: dict) -> int | None:
    target = (case.get("expect") or {}).get("db") or {}
    if target.get("lead"):
        return int(target["lead"])
    khach = str(case.get("khach") or "")
    return int(khach.lstrip("#")) if khach.lstrip("#").isdigit() else None


def as_day(value) -> date:
    return date.fromisoformat(value) if isinstance(value, str) else value


def build_steps(case: dict, say: str | list | None) -> list[dict]:
    day = as_day(case.get("hom_nay") or case.get("today") or DEFAULT_DAY)
    if case.get("steps"):
        return [{**st, "day": as_day(st.get("hom_nay") or st.get("today") or day)} for st in case["steps"]]
    messages = say if isinstance(say, list) else [say]
    return [{"day": day, "say": m} for m in messages]


def fold(text: str) -> str:
    """Chữ thường, bỏ dấu tiếng Việt, để so chuỗi trong tóm tắt không lệ thuộc cách đặt dấu."""
    text = unicodedata.normalize("NFD", (text or "").lower().replace("đ", "d"))
    return "".join(ch for ch in text if unicodedata.category(ch) != "Mn")


def summary_lines(blocks: list) -> list[str]:
    out = []
    for b in blocks:
        summary = b.get("summary") if isinstance(b, dict) else None
        if summary:
            out += list(summary.get("added") or [])
            out += [r.get("new", "") if isinstance(r, dict) else str(r) for r in (summary.get("replaced") or [])]
    return out


def kinds(blocks: list) -> set[str]:
    return {b.get("kind") for b in blocks if isinstance(b, dict)}


def direction(before: dict | None, after: dict | None) -> str | None:
    if not before or not after or before.get("score") is None or after.get("score") is None:
        return None
    delta = after["score"] - before["score"]
    return "tang" if delta > 0 else "giam" if delta < 0 else "giu"


def judge_inputs(blocks: list, summaries: dict) -> dict:
    """Câu trả lời tra cứu (khối answer có trích dẫn) và dòng tóm tắt mới của một tin, kèm tóm tắt cũ của khách, để
    tools/judge_llm.py chấm (ADR-051)."""
    answers = [{"text": b["text"], "raw_ids": [c["raw_entry_id"] for c in b["citations"]]}
               for b in blocks if b.get("kind") == "answer" and b.get("citations")]
    summary = [{"lead_id": b["lead_id"], "before": summaries.get(b["lead_id"]), "lines": summary_lines([b])}
               for b in blocks if b.get("kind") == "write" and summary_lines([b])]
    return {"answers": answers, "summary": summary}


def rag_notes(db: Session, raw_id: int) -> str:
    """Ghi chép của khách có ghi chú raw_id, cùng dạng reads.answer_about_lead đưa cho LLM trả lời."""
    lead_id = db.get_one(RawEntry, raw_id).lead_id
    raws = db.scalars(
        select(RawEntry)
        .where(RawEntry.lead_id == lead_id, RawEntry.undone_at.is_(None))
        .order_by(RawEntry.occurred_at, RawEntry.id)
    ).all()
    return "\n".join(
        f"[{r.id}] ({r.occurred_at:%d/%m/%Y}, {SOURCE_LABEL.get(r.source, r.source)}) {mask(r.text_original)}"
        for r in raws
    )


def run_once(case: dict, say) -> dict:
    """Một lần chạy một cách nói (hoặc một chuỗi bước), đọc kết quả rồi rollback."""
    expect = case.get("expect") or {}
    connection = engine.connect()
    outer = connection.begin()
    db = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        db.execute(text("DELETE FROM llm_cache"))
        lead_id = lead_of(case)
        before_events = base.events_by_type(db, lead_id) if lead_id else {}
        before_ids = set(db.scalars(select(LeadEvent.id).where(LeadEvent.lead_id == lead_id))) if lead_id else set()
        before_counts = base.counts(db)
        sessions: dict = {}
        steps_out, replies, first_state = [], [], None
        for step in build_steps(case, say):
            day = step["day"]
            if day not in sessions:
                sessions[day] = service.start_session(db, day)  # chấm lại theo ngày mới (ADR-019)
            state_before = base.lead_state(db, db.get_one(Lead, lead_id)) if lead_id else None
            first_state = first_state or state_before
            summaries = dict(db.execute(select(Lead.id, Lead.summary_md)).all())  # tóm tắt trước tin, cho judge
            cur["turn"] += 1
            t0 = time.monotonic()
            reply = service.handle_message(db, sessions[day], step["say"], day)
            emit(kind="turn", run=cur["run"], turn=cur["turn"], ms=int((time.monotonic() - t0) * 1000), type=reply.type,
                 ttft_ms=(getattr(reply, "timing", None) or {}).get("ttft_ms"),
                 steps=[[s.get("node"), s.get("ms")] for s in reply.steps if s.get("state") == "done"])
            state_after = base.lead_state(db, db.get_one(Lead, lead_id)) if lead_id else None
            replies.append(reply)
            steps_out.append({"day": str(day), "say": step["say"], "reply_type": reply.type,
                              "kinds": sorted(k for k in kinds(reply.blocks) if k),
                              "score_before": (state_before or {}).get("score"),
                              "score_after": (state_after or {}).get("score"),
                              "huong_diem": step.get("huong_diem"), "nut": step.get("nut"),
                              "judge": judge_inputs(reply.blocks, summaries)})
        for st in steps_out:  # RAW của khách được hỏi, đọc trước rollback (gồm cả ghi chú vừa ghi trong case)
            for answer in st["judge"]["answers"]:
                answer["notes"] = rag_notes(db, answer["raw_ids"][0])
        runs = db.scalars(
            select(AgentRun).where(AgentRun.session_id.in_(list(sessions.values()))).order_by(AgentRun.id)
        ).all()
        calls = [c for r in runs for c in (r.tool_calls or [])]
        state = None
        new_events: dict[str, list[str]] = {}
        if lead_id:
            state = base.lead_state(db, db.get_one(Lead, lead_id))
            after_events = base.events_by_type(db, lead_id)
            state["events_added"] = {
                t: after_events.get(t, 0) - before_events.get(t, 0) for t in set(after_events) | set(before_events)
            }
            for e in db.scalars(select(LeadEvent).where(LeadEvent.lead_id == lead_id, LeadEvent.undone_at.is_(None))):
                if e.id not in before_ids:
                    new_events.setdefault(e.type, []).append(str(e.occurred_at) if e.occurred_at else None)
        elif "new_lead" in (expect.get("db") or {}):
            lead = db.scalars(
                select(Lead).where(Lead.display_name == expect["db"]["new_lead"]).order_by(Lead.id.desc())
            ).first()
            state = base.lead_state(db, lead) if lead else {"missing": True}
        raws = {}
        if expect.get("citations_in_raw"):
            rows = db.execute(text("SELECT id, lead_id, text_original FROM raw_entries")).all()
            raws = {i: (lid, txt) for i, lid, txt in rows}
        return {
            "messages": [st["say"] for st in steps_out],
            "steps": steps_out,
            "reply_types": [r.type for r in replies],
            "blocks": [b for r in replies for b in r.blocks],
            "last_blocks": list(replies[-1].blocks) if replies else [],
            "texts": [r.text for r in replies],
            "calls": [{"name": c["name"], "args": c["args"], "ok": c["ok"]} for c in calls],
            "guardrails": [g for r in runs for g in (r.guardrails or [])],
            "status": [r.status for r in runs],
            "latency_ms": [r.latency_ms for r in runs],
            "tokens": sum(r.tokens or 0 for r in runs),
            "provider": next((r.provider for r in runs if r.provider), None),
            "state_before": first_state,
            "state": state,
            "new_events": new_events,
            "wrote": base.counts(db) != before_counts,
            "raws": raws,
        }
    finally:
        db.close()
        outer.rollback()
        connection.close()


# ---------- chấm ----------


def judge(run: dict, case: dict) -> dict:
    expect = case.get("expect") or {}
    out = base.judge(run, expect)
    checks = out["checks"]
    state = run["state"] or {}
    if expect.get("args"):
        # eval/run.py chỉ xét lời gọi đầu tiên của mỗi tool; ở đây gộp mọi lời gọi được chấp nhận, cả khi một tin (từ
        # 09/10: model tách một ghi chú thành hai lời gọi không bị chấm thiếu trường ở lời gọi đầu).
        action = [c for c in run["calls"] if c["name"] not in base.SKIP and c["ok"]]
        out["tp"] = out["fp"] = out["fn"] = 0
        for tool, want in expect["args"].items():
            got = set().union(*[base.pairs(c["args"]) for c in action if c["name"] == tool])
            want_pairs = base.expected_pairs(want)
            out["tp"] += len(got & want_pairs)
            out["fp"] += len(got - want_pairs)
            out["fn"] += len(want_pairs - got)
            checks[f"args.{tool}"] = want_pairs <= got
    # db: so được giá trị trống và số (eval/run.py so mọi thứ dưới dạng chuỗi)
    for key, want in (expect.get("db") or {}).items():
        if key in SELF_KEYS:
            continue
        got = state.get(key)
        if want is None:
            checks[f"db.{key}"] = got is None
        elif isinstance(want, (int, float)) and not isinstance(want, bool):
            checks[f"db.{key}"] = got == want
        else:
            checks[f"db.{key}"] = got == str(want)
    seen = case.get("tu_van_vien_thay") or {}
    extra = case.get("kiem_them") or {}
    steps = run["steps"]
    # hướng điểm: từng bước có nhãn, hoặc nhãn cấp case cho tin cuối
    for i, st in enumerate(steps, 1):
        want = st.get("huong_diem") or (seen.get("huong_diem") if i == len(steps) else None)
        if want:
            got = direction({"score": st["score_before"]}, {"score": st["score_after"]})
            if got is not None:
                checks[f"huong_diem.{i}"] = got == want
    # nút: từng bước hoặc tin cuối
    for i, st in enumerate(steps, 1):
        want = st.get("nut") or (seen.get("nut") if i == len(steps) else None)
        if want:
            k = set(st["kinds"])
            checks[f"nut.{i}"] = {
                "khong": not (k & {"confirm", "choose"}),
                "xac_nhan": "confirm" in k,
                "chon_khach": "choose" in k,
            }.get(want, False)
    if seen.get("tom_tat_moi") is not None:
        checks["tom_tat_moi"] = bool(summary_lines(run["last_blocks"])) == bool(seen["tom_tat_moi"])
    for t, days in (extra.get("ngay_moc") or {}).items():
        checks[f"ngay_moc.{t}"] = sorted(map(str, days)) == sorted(d for d in run["new_events"].get(t, []) if d)
    for n, want_kinds in (extra.get("khoi_buoc") or {}).items():
        idx = int(n) - 1
        got = set(steps[idx]["kinds"]) if 0 <= idx < len(steps) else set()
        checks[f"khoi_buoc.{n}"] = set(want_kinds) <= got
    if "ds_khach" in extra:
        # danh sách khách tư vấn viên thấy (17/10): tập mã trong khối lead_list của tin cuối, phải đúng bằng nhãn
        lists = [b for b in run["last_blocks"] if b.get("kind") == "lead_list"]
        got_ids = {it.get("lead_id") for b in lists for it in b.get("items") or []}
        checks["ds_khach"] = bool(lists) and got_ids == set(extra["ds_khach"])
    lines = fold(" ".join(summary_lines(run["blocks"])))
    banned = [fold(b) for b in (extra.get("tom_tat_khong_co") or [])]
    if banned:
        checks["tom_tat_khong_co"] = not any(b in lines for b in banned)
    kept = [fold(b) for b in (extra.get("tom_tat_co") or [])]
    if kept:
        checks["tom_tat_co"] = all(b in lines for b in kept)
    tools_kq = tools_ket_qua(run["calls"], expect)
    if tools_kq is not None:
        checks["tools_kq"] = tools_kq
    out["passed"] = all(checks.values()) if checks else False  # đạt cả đường đi
    out["dat_ket_qua"] = dat_ket_qua(checks, case)
    return out


def runnable(case: dict) -> str | None:
    """Lý do bỏ qua một case (chưa viết xong), hoặc None nếu chạy được."""
    if case.get("cho_son"):
        return "nhãn chờ PO trả lời (A4)"
    if case.get("tinh_suat") is False and case.get("tap") == "test":
        return "không tính suất"
    if case.get("steps"):
        return None if all(st.get("say") for st in case["steps"]) else "thiếu câu ở một bước"
    say = case.get("variants") or case.get("say")
    if not say:
        return "chưa có câu tư vấn viên gõ"
    if not (case.get("expect") or case.get("tu_van_vien_thay")):
        return "chưa có kỳ vọng"
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", required=True, nargs="+", help="một hay nhiều file case, chạy nối tiếp")
    ap.add_argument("--k", type=int, default=3)
    ap.add_argument("--only", default=None, help="chỉ chạy case có id bắt đầu bằng chuỗi này")
    ap.add_argument("--out", required=True, help="đường dẫn không đuôi, ghi <out>.json")
    args = ap.parse_args()
    tracing.client = lambda: None  # không gửi trace

    keys = {"fpt": s.fpt_api_key, "openai": s.openai_api_key}
    need = {spec.partition(":")[0] for role in ("agent", "json") for spec in gateway.chain(role)}
    missing = sorted(p for p in need if not keys.get(p))
    if missing:
        sys.exit(f"Thiếu key cho {', '.join(missing)}: đặt FPT_API_KEY / OPENAI_API_KEY trong .env rồi chạy lại.")

    cases = [c for f in args.cases for c in (yaml.safe_load(Path(f).read_text(encoding="utf-8")) or [])]
    if args.only:
        cases = [c for c in cases if str(c["id"]).startswith(args.only)]
    print(f"model agent={gateway.chain('agent')} json={gateway.chain('json')} · barem {s.barem_version} · k={args.k}",
          flush=True)
    results, skipped = [], []
    for case in cases:
        why = runnable(case)
        if why:
            skipped.append((case["id"], why))
            continue
        runs = []
        variants = [None] if case.get("steps") else (case.get("variants") or [case["say"]])
        for v, say in enumerate(variants):
            for i in range(args.k):
                cur["run"] += 1
                one = run_once(case, say)
                emit(kind="run", run=cur["run"], messages=one["messages"])
                one.update(judge(one, case))
                one.pop("raws")
                runs.append({"variant": v, "try": i, **one})
                failed = [k for k, ok in one["checks"].items() if not ok]
                verdict = "đạt" if one["passed"] else "TRƯỢT " + ", ".join(failed)
                if not one["passed"] and one["dat_ket_qua"]:
                    verdict += " (đạt theo kết quả)"
                print(f"{case['id']} v{v} #{i}: {verdict}", flush=True)
        results.append({
            "id": case["id"], "what": case.get("what") or case.get("tinh_huong") or "", "expect": case.get("expect") or {},
            "tap": case.get("tap"), "tang": case.get("tang"), "nhom": case.get("nhom"), "runs": runs,
        })
    for cid, why in skipped:
        print(f"bỏ qua {cid}: {why}")
    if not results:
        sys.exit("Không có case nào chạy được.")
    summary = base.summarize(results)
    out = Path(args.out + ".json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"summary": summary, "cases": results, "skipped": skipped}, ensure_ascii=False, indent=1,
                              default=str), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("runs", "pass_rate", "pass_k", "latency_p95_ms")}, ensure_ascii=False))
    print(f"→ {out}")


if __name__ == "__main__":
    main()
