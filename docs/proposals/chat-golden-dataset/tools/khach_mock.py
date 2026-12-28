r"""Xuất bảng khách mock để người viết case chọn khách (chỉ đọc DB, không gọi LLM).

    DATABASE_URL=postgresql+psycopg://p102:p102dev@localhost:5433/p102 PYTHONPATH=$PWD \
    .venv/Scripts/python <golden>/tools/khach_mock.py > <golden>/khach-mock.md

Điểm, hạng tính lại bằng barem ở ngày 04/10/2026 (ngày mặc định của case). Không in kênh liên lạc hay họ tên đầy đủ.
"""

import sys
from collections import Counter
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.config import get_settings
from src.db.models import CarModel, Lead, LeadEvent, LeadInterestedModel, RawEntry
from src.db.session import engine
from src.db.signals import current_cycle, signals_from
from src.scoring.barem import load_barem
from src.scoring.engine import score

sys.stdout.reconfigure(encoding="utf-8")
DAY = date(2026, 10, 4)
FIN = {"insufficient": "chưa đủ", "enough_with_loan": "đủ nếu vay", "enough_cash": "đủ tiền mặt"}
CO = {"self": "tự quyết", "yes_involved": "có, đã tham gia", "yes_not_involved": "có, chưa tham gia"}
EV = {"test_drive": "lái thử", "deposit": "cọc", "deposit_cancelled": "huỷ cọc", "contact": "liên lạc",
      "purchased": "đã mua"}
OUT = {"answered": "nghe", "no_answer": "không nghe", "rejected": "từ chối"}


def main() -> None:
    barem = load_barem(get_settings().barem_version)
    with Session(engine) as db:
        leads = list(db.scalars(select(Lead).order_by(Lead.id)))
        names = Counter(lead.display_name for lead in leads)
        rows = []
        for lead in leads:
            events = list(db.scalars(select(LeadEvent).where(LeadEvent.lead_id == lead.id)))
            links = list(db.scalars(select(LeadInterestedModel).where(LeadInterestedModel.lead_id == lead.id)))
            models = list(db.scalars(
                select(CarModel.name).join(LeadInterestedModel, LeadInterestedModel.car_model_id == CarModel.id)
                .where(LeadInterestedModel.lead_id == lead.id, LeadInterestedModel.removed_at.is_(None))
            ))
            result = score(signals_from(lead, events, links), barem, DAY)
            raws = list(db.scalars(select(RawEntry).where(RawEntry.lead_id == lead.id)))
            images = sum(r.source == "image" for r in raws)
            marks = []
            for e in current_cycle(events):
                label = EV.get(e.type, e.type)
                if e.type == "contact" and e.contact_outcome:
                    label += f" ({OUT.get(e.contact_outcome, e.contact_outcome)})"
                marks.append(f"{label} {e.occurred_at:%d/%m}" if e.occurred_at else label)
            if len(marks) > 4:
                marks = marks[:2] + [f"… {len(marks) - 3} mốc …"] + marks[-1:]
            status = "invalid" if lead.status == "invalid" else ("ẩn" if lead.hidden_at else "hiện")
            empty = [n for n, v in (("tài chính", lead.finance), ("người cùng quyết", lead.co_decider),
                                    ("ngày mua", lead.expected_purchase_date)) if v is None]
            cells = [
                f"#{lead.id}",
                lead.display_name + (" ⚠ trùng tên" if names[lead.display_name] > 1 else ""),
                status,
                f"{result.score} {result.tier}",
                FIN.get(lead.finance, "—"),
                CO.get(lead.co_decider, "—"),
                f"{lead.expected_purchase_date:%d/%m/%Y}" if lead.expected_purchase_date else "—",
                ", ".join(models) or "—",
                "; ".join(marks) or "—",
                f"{len(raws)}" + (f" ({images} ảnh)" if images else ""),
                str(len(lead.summary_md or "")),
                ", ".join(empty) or "—",
            ]
            rows.append("| " + " | ".join(cells) + " |")
    print("# Bảng khách mock để chọn khi viết case\n")
    print(f"Sinh tự động từ DB local bằng `tools/khach_mock.py`; điểm, hạng tính bằng barem {get_settings().barem_version} "
          f"ở ngày {DAY:%d/%m/%Y}. Khách giả, không có kênh liên lạc. Mốc chỉ tính chu kỳ hiện tại (sau lần mua gần nhất).\n")
    print("Gợi ý chọn: tầng 1 dùng khách đang hiện; ghi vào trường còn trống thì chọn khách có cột cuối ghi trường đó; "
          "\"trường đã có giá trị\" (cũ → mới) thì chọn khách đã có; tra cứu chọn khách nhiều ghi chú; trùng tên chọn dòng "
          "có ⚠. Hai khách ẩn và hai khách invalid dùng cho tình huống ẩn, hiện lại, trùng.\n")
    print("| Mã | Tên gọi | Trạng thái | Điểm, hạng | Tài chính | Người cùng quyết | Ngày mua | Mẫu xe | Mốc | Ghi chú | "
          "Ký tự tóm tắt | Trường trống |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    print("\n".join(rows))


if __name__ == "__main__":
    main()
