r"""In lý do "Vì sao nóng" của từng khách trong một bộ xếp hạng, làm tài liệu chấm lời giải thích ở buổi đóng vai.

    python giai_thich.py ../xep-hang/D-XH-01.yaml [số lý do, mặc định 5]

Lý do lấy bằng chính hàm giải thích của hệ thống (`src/scoring/explain.py`) từ tín hiệu của khách, giống thẻ khách
(US-02: tối đa 5 lý do bằng lời, không điểm thành phần). Không in điểm, hạng hay trọng số, để người chấm chấm mù (ADR-009).
Không cần DB, không gọi LLM.
"""

import os
import sys
from pathlib import Path

import yaml

# Đặt ở docs/proposals/chat-golden-dataset/tools/ thì gốc repo là thư mục cha thứ 5 của file; nếu không thì đặt
# AUTOLEAD_REPO.
_FILE = Path(__file__).resolve()
_IN_REPO = _FILE.parents[4] if len(_FILE.parents) > 4 else _FILE.parent
REPO = Path(os.environ.get("AUTOLEAD_REPO") or _IN_REPO)
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.stdout.reconfigure(encoding="utf-8")

from src.scoring.barem import load_barem  # noqa: E402
from src.scoring.engine import score  # noqa: E402
from src.scoring.explain import explain_contributions  # noqa: E402
from xep_hang import to_signals  # noqa: E402


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit("Cần đường dẫn bộ xếp hạng, vd. ../xep-hang/D-XH-01.yaml")
    data = yaml.safe_load(Path(sys.argv[1]).read_text(encoding="utf-8"))
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    barem = load_barem(str(data.get("barem") or "v0"))
    print(f"# Lời giải thích để chấm — bộ {data['id']}\n")
    print("Mỗi người chấm riêng, thang 1–5: lời giải thích có giúp tôi hiểu vì sao khách được ưu tiên như vậy và chuẩn bị "
          "cuộc gọi không? Ghi điểm vào cham-giai-thich.csv, cột muc là mã dưới đây.\n")
    for k in data.get("khach") or []:
        if not (k.get("mo_ta") or "").strip():
            continue
        result = score(to_signals(k.get("tin_hieu") or {}), barem, data["today"])
        reasons = explain_contributions([c.model_dump() for c in result.contributions], limit=limit)
        print(f"## {data['id']}:{k['ma']}\n")
        print(f"{k['mo_ta'].strip()}\n")
        print("Vì sao được ưu tiên như vậy:\n")
        print("\n".join(f"- {r}" for r in reasons) if reasons else "- chưa rõ")
        print()


if __name__ == "__main__":
    main()
