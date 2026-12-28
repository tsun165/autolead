r"""Seed lại DB local với ngày "hôm nay" cố định (mặc định 2026-10-04), để trạng thái khách mock không phụ thuộc ngày seed.

    DATABASE_URL=postgresql+psycopg://p102:p102dev@localhost:5433/p102 PYTHONPATH=$PWD \
    .venv/Scripts/python <golden>/tools/seed_co_dinh.py [2026-10-04]

`src/db/seed.py` lấy ngày bằng `date.today()`: seed vào hôm khác thì mọi ngày (mốc, ghi chú, ngày dự kiến mua) dịch theo,
và kỳ vọng của case golden có thể sai. Script đặt `seed.TODAY` rồi gọi `seed()` (xoá sạch rồi nạp lại, như
`python -m src.db.seed`). Chỉ chạy với DB localhost. Không sửa code repo.
"""

import sys
from datetime import date

from src.config import get_settings
from src.db import seed as seed_module

url = get_settings().database_url
if "localhost" not in url and "127.0.0.1" not in url:
    sys.exit("Chỉ seed DB local (localhost). Đặt DATABASE_URL trỏ về DB local rồi chạy lại.")
day = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date(2026, 10, 4)
seed_module.TODAY = day
seed_module.seed()
print(f"Ngày seed cố định: {day}")
