r"""Tính điểm và hạng kỳ vọng của từng case từ tín hiệu kỳ vọng, bằng barem (nhãn "theo barem" của kế hoạch).

    DATABASE_URL=postgresql+psycopg://p102:p102dev@localhost:5433/p102 PYTHONPATH=$PWD \
    .venv/Scripts/python <golden>/tools/expected.py --cases <golden>/test.yaml [--only T-GV]

Không gọi LLM, chỉ đọc DB. Lấy trạng thái hiện tại của khách mock, áp thay đổi ghi ở `expect.db` (và kết quả liên lạc
trong `expect.args`), rồi chấm bằng `src/scoring/engine.py` theo ngày "hôm nay" của case (case nhiều tin: ngày của tin
cuối). In bảng: điểm, hạng trước → kỳ vọng; hướng điểm theo barem so với hướng người viết ghi; ba lý do chính.
Lệch hướng không có nghĩa nhãn sai: có thể barem chưa phản ánh ý nghề. Đem ra buổi gán nhãn; script không sửa file case.
Muốn kiểm hạng thì tự điền `expect.db.tier` theo cột "kỳ vọng".
Case có `kiem_them.ds_khach` (17/10): in thêm bảng so danh sách khách nhãn với bộ lọc của app (`filter_leads`).
"""

import argparse
import sys
from datetime import date
from pathlib import Path

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.agents.chat.claims import LeadFilter
from src.agents.chat.reads import filter_leads
from src.config import get_settings
from src.db.models import CarModel, Lead, LeadEvent, LeadInterestedModel
from src.db.session import engine
from src.db.signals import signals_from
from src.scoring.barem import load_barem
from src.scoring.engine import LeadSignals, score
from src.scoring.explain import explain_contributions

sys.stdout.reconfigure(encoding="utf-8")
DEFAULT_DAY = date(2026, 10, 4)
DIRECTION = {"tang": "tăng", "giam": "giảm", "giu": "giữ"}


def as_day(value) -> date:
    return date.fromisoformat(value) if isinstance(value, str) else value


def days(case: dict) -> tuple[date, date]:
    day = as_day(case.get("hom_nay") or case.get("today") or DEFAULT_DAY)
    steps = case.get("steps") or []
    if not steps:
        return day, day
    first = as_day(steps[0].get("hom_nay") or steps[0].get("today") or day)
    last = as_day(steps[-1].get("hom_nay") or steps[-1].get("today") or day)
    return first, last


def lead_of(case: dict) -> int | None:
    target = (case.get("expect") or {}).get("db") or {}
    if target.get("lead"):
        return int(target["lead"])
    khach = str(case.get("khach") or "")
    return int(khach.lstrip("#")) if khach.lstrip("#").isdigit() else None


def person_direction(case: dict) -> str | None:
    """Hướng người ghi cho cả case: một tin thì lấy nhãn cấp case; nhiều tin thì gộp nhãn từng tin (cùng phạm vi với
    phép so của barem, từ trước tin đầu tới sau tin cuối)."""
    steps = case.get("steps") or []
    labels = [st.get("huong_diem") for st in steps if st.get("huong_diem")]
    if not steps:
        return (case.get("tu_van_vien_thay") or {}).get("huong_diem") or None
    if not labels:
        return None
    if "tang" in labels and "giam" not in labels:
        return "tang"
    if "giam" in labels and "tang" not in labels:
        return "giam"
    return "giu" if set(labels) == {"giu"} else None


def contact_outcome(expect: dict) -> str | None:
    for args in (expect.get("args") or {}).values():
        if isinstance(args, dict) and args.get("contact_outcome"):
            return args["contact_outcome"]
    return None


def apply(signals: LeadSignals, names: set[str], case: dict) -> tuple[LeadSignals, list[str]]:
    expect = case.get("expect") or {}
    want = expect.get("db") or {}
    data, notes = signals.model_dump(), []
    for field in ("finance", "co_decider"):
        if field in want:
            data[field] = want[field] or "unknown"
    if "expected_purchase_date" in want:
        data["expected_purchase_date"] = as_day(want["expected_purchase_date"]) if want["expected_purchase_date"] else None
    if want.get("models_has"):
        data["interested_model_count"] = len(names | set(want["models_has"]))
    if (case.get("kiem_them") or {}).get("so_mau_xe") is not None:
        data["interested_model_count"] = int(case["kiem_them"]["so_mau_xe"])
    added = want.get("events_added") or {}
    if added.get("test_drive", 0) > 0:
        data["test_drive_done"] = True
    if added.get("deposit", 0) > 0:
        data["deposit_status"] = "placed"
    if added.get("deposit_cancelled", 0) > 0:
        data["deposit_status"] = "cancelled"
    if added.get("contact", 0) > 0:
        outcome = contact_outcome(expect)
        if outcome == "no_answer":
            data["consecutive_no_answer"] += added["contact"]
        elif outcome == "rejected":
            data["consecutive_no_answer"], data["last_contact_rejected"] = 0, True
        elif outcome == "answered":
            data["consecutive_no_answer"], data["last_contact_rejected"] = 0, False
        else:
            notes.append("có mốc liên lạc nhưng chưa ghi kết quả ở expect.args")
    if added.get("purchased", 0) > 0:
        notes.append("có mua xe (chu kỳ mới): script chưa tính, kiểm tay")
    return LeadSignals(**data), notes


def list_rows(db: Session, cases: list) -> list[str]:
    """Case có kiem_them.ds_khach (17/10): chạy bộ lọc của app với tham số đáp án, so với nhãn. Nhãn do người suy ra
    theo spec; LỆCH thì hoặc nhãn sai, hoặc bộ lọc sai, đem ra hỏi PO."""
    rows = []
    for case in cases:
        want = (case.get("kiem_them") or {}).get("ds_khach")
        args = ((case.get("expect") or {}).get("args") or {}).get("search_leads")
        if want is None or args is None:
            continue
        what, leads = filter_leads(db, LeadFilter(**args), days(case)[1])
        got = sorted(x.id for x in leads)
        match = "khớp" if got == sorted(want) else "**LỆCH**"
        rows.append(f"| {case['id']} | {what} | {sorted(want)} | {got} | {match} |")
    return rows


def reasons(result) -> str:
    lines = explain_contributions([c.model_dump() for c in result.contributions], limit=3)
    return "; ".join(lines) if lines else "—"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", required=True)
    ap.add_argument("--only", default=None)
    args = ap.parse_args()
    cases = yaml.safe_load(Path(args.cases).read_text(encoding="utf-8")) or []
    if args.only:
        cases = [c for c in cases if str(c["id"]).startswith(args.only)]
    barem = load_barem(get_settings().barem_version)
    rows, skipped = [], []
    with Session(engine) as db:
        lists = list_rows(db, cases)
        for case in cases:
            want = (case.get("expect") or {}).get("db") or {}
            first, last = days(case)
            lead_id = lead_of(case)
            if lead_id:
                lead = db.get(Lead, lead_id)
                if lead is None:
                    skipped.append((case["id"], f"không có khách #{lead_id}"))
                    continue
                events = list(db.scalars(select(LeadEvent).where(LeadEvent.lead_id == lead_id)))
                models = list(db.scalars(select(LeadInterestedModel).where(LeadInterestedModel.lead_id == lead_id)))
                names = set(db.scalars(
                    select(CarModel.name).join(LeadInterestedModel, LeadInterestedModel.car_model_id == CarModel.id)
                    .where(LeadInterestedModel.lead_id == lead_id, LeadInterestedModel.removed_at.is_(None))
                ))
                now = signals_from(lead, events, models)
                before = score(now, barem, first)
                who = f"#{lead_id} {lead.display_name}"
            elif want.get("new_lead"):
                now, names, before, who = LeadSignals(), set(), None, f"mới: {want['new_lead']}"
            else:
                skipped.append((case["id"], "không đổi trạng thái khách (tra cứu, ngoài phạm vi…) hoặc chưa ghi khách"))
                continue
            expected_signals, notes = apply(now, names, case)
            after = score(expected_signals, barem, last)
            barem_dir = None
            if before is not None:
                delta = after.score - before.score
                barem_dir = "tang" if delta > 0 else "giam" if delta < 0 else "giu"
            person = person_direction(case)
            match = "—" if not person or not barem_dir else ("khớp" if person == barem_dir else "**LỆCH**")
            tier_want = want.get("tier")
            if tier_want and tier_want != after.tier:
                notes.append(f"expect.db.tier đang ghi {tier_want}")
            rows.append(
                f"| {case['id']} | {who} | {last} | "
                f"{'—' if before is None else f'{before.score} {before.tier}'} → **{after.score} {after.tier}** | "
                f"{DIRECTION.get(barem_dir, '—')} | {DIRECTION.get(person, '—')} | {match} | {reasons(after)} | "
                f"{'; '.join(notes) or ''} |"
            )
    print(f"Barem {get_settings().barem_version}. Điểm trước: trạng thái hiện tại của khách ở ngày tin đầu; kỳ vọng: sau "
          "khi áp `expect.db`, ở ngày tin cuối.\n")
    print("| Case | Khách | Ngày | Trước → kỳ vọng | Hướng theo barem | Hướng người ghi | | Lý do chính (barem) | Ghi chú |")
    print("|---|---|---|---|---|---|---|---|---|")
    print("\n".join(rows) if rows else "| (không có case nào tính được) |")
    for cid, why in skipped:
        print(f"\n- bỏ qua {cid}: {why}")
    if lists:
        print("\nDanh sách khách (kiem_them.ds_khach) so với bộ lọc của app, tham số lấy từ expect.args.search_leads:\n")
        print("| Case | Bộ lọc | Nhãn | Bộ lọc ra | |")
        print("|---|---|---|---|---|")
        print("\n".join(lists))


if __name__ == "__main__":
    main()
