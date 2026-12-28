"""Chấm bộ xếp hạng thử bằng barem và so với thứ tự người xếp (pilot, soạn 06/10/2026).

Chạy từ bất kỳ đâu, bằng Python của repo AutoLead (cần pydantic, PyYAML):
    python xep_hang.py [file bộ xếp hạng]

Mặc định đọc xep_hang_R1.yaml cùng thư mục. Đường dẫn repo lấy từ biến AUTOLEAD_REPO nếu có.
Không cần DB, không gọi LLM. Điểm barem chỉ hiện khi file đã có thứ tự của ít nhất một người,
để người xếp không bị điểm dẫn dắt (chấm mù, ADR-009).
"""

import os
import sys
from itertools import combinations
from pathlib import Path

import yaml

# Đặt ở docs/proposals/chat-golden-dataset/tools/ thì gốc repo là thư mục cha thứ 5 của file; nếu không thì đặt
# AUTOLEAD_REPO.
_FILE = Path(__file__).resolve()
_IN_REPO = _FILE.parents[4] if len(_FILE.parents) > 4 else _FILE.parent
REPO = Path(os.environ.get("AUTOLEAD_REPO") or _IN_REPO)
sys.path.insert(0, str(REPO))

from src.scoring.barem import load_barem  # noqa: E402
from src.scoring.engine import LeadSignals, score  # noqa: E402

HERE = Path(__file__).resolve().parent


def to_signals(raw: dict) -> LeadSignals:
    return LeadSignals(
        finance=raw.get("finance") or "unknown",
        co_decider=raw.get("co_decider") or "unknown",
        interested_model_count=raw.get("so_mau_xe") or 0,
        expected_purchase_date=raw.get("ngay_du_kien"),
        test_drive_done=bool(raw.get("lai_thu")),
        deposit_status=raw.get("coc") or "none",
        consecutive_no_answer=raw.get("khong_nghe_lien_tiep") or 0,
        last_contact_rejected=bool(raw.get("tu_choi")),
    )


def check_order(name: str, order: list, ids: list) -> list | None:
    if not order:
        return None
    if sorted(order) != sorted(ids):
        sys.exit(f"Thứ tự của {name} phải có đủ {len(ids)} mã, mỗi mã một lần: {ids}. Đang có: {order}")
    return order


def compare(order: list, points: dict) -> tuple[int, int, list, list]:
    """Pairs where the person and the barem agree. Barem ties are counted apart, not as agreement."""
    pos = {m: i for i, m in enumerate(order)}
    agree, total, diff, ties = 0, 0, [], []
    for x, y in combinations(order, 2):
        if points[x] == points[y]:
            ties.append((x, y))
            continue
        total += 1
        person_first = x if pos[x] < pos[y] else y
        barem_first = x if points[x] > points[y] else y
        if person_first == barem_first:
            agree += 1
        else:
            diff.append((person_first, barem_first, x, y))
    return agree, total, diff, ties


def between_people(a: list, b: list) -> tuple[int, int]:
    pa, pb = {m: i for i, m in enumerate(a)}, {m: i for i, m in enumerate(b)}
    pairs = list(combinations(a, 2))
    same = sum((pa[x] < pa[y]) == (pb[x] < pb[y]) for x, y in pairs)
    return same, len(pairs)


def pct(a: int, b: int) -> str:
    return f"{a}/{b} cặp ({a / b:.0%})" if b else "—"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "xep_hang_R1.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    leads = {k["ma"]: k for k in data["khach"]}
    ids = list(leads)
    orders = {
        who: check_order(who, (data.get("thu_tu") or {}).get(who) or [], ids) for who in ("cham_a", "cham_b", "chot")
    }
    orders = {who: o for who, o in orders.items() if o}

    print(f"Bộ {data['id']} · hôm nay {data['today']} · barem {data['barem']} · {len(ids)} khách")
    if not orders:
        print("\nChưa có thứ tự của người nào. Đọc từng khách, tự xếp RIÊNG rồi điền vào thu_tu trong file:\n")
        for m, k in leads.items():
            print(f"[{m}] {k['mo_ta']}\n")
        print("Script chỉ hiện điểm barem sau khi đã có thứ tự của người (chấm mù).")
        return

    barem = load_barem(data["barem"])
    results = {m: score(to_signals(k["tin_hieu"]), barem, data["today"]) for m, k in leads.items()}
    points = {m: r.score for m, r in results.items()}
    ranked = sorted(ids, key=lambda m: -points[m])
    print("\nĐiểm barem (cao → thấp): " + " · ".join(f"{m} {points[m]} {results[m].tier}" for m in ranked))

    for who, order in orders.items():
        agree, total, diff, ties = compare(order, points)
        print(f"\n{who}: thứ tự {' > '.join(order)}")
        print(f"  khớp barem: {pct(agree, total)}" + (f" · {len(ties)} cặp barem bằng điểm, không tính" if ties else ""))
        for person_first, barem_first, x, y in diff:
            print(
                f"  lệch {x}–{y}: người gọi {person_first} trước, barem xếp {barem_first} trên "
                f"({x} {points[x]} · {y} {points[y]})"
            )

    if "cham_a" in orders and "cham_b" in orders:
        same, total = between_people(orders["cham_a"], orders["cham_b"])
        print(f"\nHai người chấm xếp giống nhau: {pct(same, total)}")
    print("\nNgưỡng goals.md: xếp hạng đúng theo cặp ≥ 80%. Cặp lệch là chất liệu để bàn, không phải lỗi của người xếp.")


if __name__ == "__main__":
    main()
