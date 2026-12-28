"""Mock dealer Excel for the spreadsheet import (ADR-045): 10 customers, happy case.

Laid out like a real dealer file, i.e. deliberately not 3NF: banner and merged group headers,
care notes piled up in one cell, several models in one cell, salesperson and list price repeated
on every row, plus dirty values (phone stored as a number, mixed date formats, "vf5"-style names).
Every row still has a name, a contact channel and something about what the customer wants.
Phones use 0911000001-010 so they never collide with the seeded leads (0900000001-038).

Run: python -m src.db.mock.gen_import_xlsx  ->  src/db/mock/import_khach_10.xlsx
"""

from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

OUT = Path(__file__).with_name("import_khach_10.xlsx")

HEADERS = [
    "STT",
    "Họ và tên",
    "Số điện thoại",
    "Zalo / Facebook",
    "Tỉnh/Thành",
    "Dòng xe quan tâm",
    "Phiên bản & Màu sắc",
    "Giá niêm yết",
    "Hình thức mua",
    "Thời gian dự kiến mua",
    "Trạng thái",
    "Ngày liên hệ gần nhất",
    "Kết quả liên hệ",
    "TVV phụ trách",
    "SĐT TVV",
    "Biển số xe cũ",
    "Ghi chú chi tiết",
]
# Merged group headers above the column titles: (title, first column, last column), 1-based.
GROUPS = [("THÔNG TIN KHÁCH HÀNG", 1, 5), ("NHU CẦU XE", 6, 10), ("TIẾN ĐỘ CHĂM SÓC", 11, 16), ("GHI CHÚ", 17, 17)]

SALES = ("Trần Minh", "0988 000 111")  # repeated on every row (2NF / 3NF violation, like real files)
PRICE = {"VF 2": "469.000.000", "VF 3": "299.000.000", "VF 5": "529.000.000", "VF 6": "689.000.000",
         "VF 7": "799.000.000", "VF 8": "1.019.000.000", "VF 9": "1.499.000.000"}  # fmt: skip

# Name, phone, zalo/fb, province, models, version-color, payment, expected, status, last contact,
# result, old plate, notes. Dates come as str, date or Excel serial number on purpose.
ROWS = [
    ("Nguyễn Văn An", "0911 000 001", "0911000001", "Hà Nội", "VF 6", "Plus - Trắng", "Trả góp 80%",
     "25/10/2026", "Đã lái thử", date(2026, 10, 8), "Nghe máy", "",
     "02/10: gọi tư vấn lần đầu, khách khen thiết kế VF6.\n05/10: hẹn cuối tuần đi lái thử.\n"
     "08/10: anh An lái thử VF6 cùng vợ, chị rất ưng; đang làm hồ sơ vay Techcombank 80%."),
    ("  Trần Thị Bình ", "0911.000.002", "fb.com/binh.tran.90", "Hà Nội", "VF 7", "Plus - Xanh", "Trả thẳng",
     "trong tháng 10", "Đã cọc", "07/10/2026", "Nghe máy", "",
     "05/10: chị Bình tự quyết, cần xe đi công tác.\n07/10: đã chuyển cọc 20 triệu, chờ xe về."),
    ("LÊ HOÀNG LONG", 911000003, "", "Bắc Ninh", "vf3", "Eco - Vàng", "Trả thẳng",
     "", "Mới", "6/10/2026", "Nghe máy nhưng bận", "99A-000.03",
     "06/10: hỏi giá lăn bánh VF3 ở Bắc Ninh, đang so với xe xăng cũ. Hẹn tuần sau gọi lại."),
    ("Phạm Minh Đức", "0911000004", "0911000004", "Hà Nội", "VF 8", "Plus - Đen", "Trả góp 70%",
     "", "Huỷ cọc", date(2026, 10, 4), "Từ chối", "",
     "28/09: đã cọc 20tr VF8.\n04/10: ngân hàng không duyệt hồ sơ vay, anh Đức xin rút cọc, nói để sang năm tính."),
    ("Hoàng Thu Hà", "0911 000 005", "0911000005", "Hà Nội", "VF5", "Plus - Xám / Đỏ", "Trả thẳng",
     "25/10/2026", "Đang tư vấn", "09/10/2026", "Nghe máy", "",
     "09/10: chị Hà mua xe cho con gái đi làm, gia đình đủ tiền mặt. Chờ con gái chọn giữa màu Xám và Đỏ."),
    ("Vũ Đức Thắng", "", "fb.com/thang.vu.88", "Hưng Yên", "VF 6, VF 7", "", "",
     "chưa rõ", "Mới", "03/10/2026", "Không nghe máy", "",
     "01/10: inbox fanpage hỏi VF6 và VF7.\n03/10: gọi 2 lần không nghe máy."),
    ("Đỗ Quang Vinh", "0911000007", "0911000007", "Hải Phòng", "VF 9", "Eco - Đen", "Trả thẳng",
     "Quý 1/2027", "Đã lái thử", 46295, "Nghe máy", "15A-000.07",  # 46295 = Excel serial of 30/09/2026
     "Khách doanh nghiệp, mua làm xe đưa đón sếp. 30/09 lái thử VF9 tại showroom. "
     "Sếp còn phải duyệt ngân sách đầu năm sau."),
    ("Bùi Thanh Mai", 911000008, "0911000008", "Hà Nội", "vf2", "Hồng", "Trả góp",
     "15/11/2026", "Đã lái thử", "1/10/2026", "Nghe máy", "",
     "01/10: lái thử VF2, thích xe nhỏ đi phố. Chồng chưa xem xe, muốn chồng đi cùng lần sau."),
    ("Ngô Văn Tú", "0911000009", "", "TP HCM", "VF 8 / VF 9", "", "Trả góp 50%",
     "đầu tháng 11", "Đang tư vấn", "2026-10-07", "Nghe máy", "51K-000.09",
     "07/10: anh Tú đang chạy xe xăng 7 chỗ, muốn đổi xe điện. Phân vân VF8 hay VF9, hỏi chính sách thu cũ đổi mới."),
    ("Đặng Thị Lan", "0911.000.010", "0911000010", "Hà Nội", "VF 3", "Eco - Vàng", "Trả thẳng",
     "20/10/2026", "Đã cọc", date(2026, 10, 9), "Nghe máy", "",
     "08/10: chị Lan đặt cọc VF3 màu Vàng, 15 triệu.\n09/10: gọi xác nhận lịch giao xe 20/10."),
]  # fmt: skip


def first_model(models: str) -> str:
    """Catalog name of the first model in the cell, for the repeated list-price column."""
    head = models.replace("/", ",").split(",")[0].strip().upper().replace("VF", "VF ").replace("  ", " ")
    return head.strip()


def build() -> Workbook:
    wb = Workbook()
    ws = wb.active
    ws.title = "Theo dõi KH T10"
    width = len(HEADERS)

    ws.cell(1, 1, "BẢNG THEO DÕI KHÁCH HÀNG THÁNG 10/2026 - SHOWROOM VINFAST (MẪU)").font = Font(bold=True, size=14)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=width)
    ws.cell(2, 1, "Người lập: Trần Minh · Cập nhật: 09/10/2026").font = Font(italic=True)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=width)

    for title, first, last in GROUPS:
        cell = ws.cell(4, first, title)
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal="center")
        if last > first:
            ws.merge_cells(start_row=4, start_column=first, end_row=4, end_column=last)

    header_fill = PatternFill("solid", fgColor="DDEBF7")
    for col, title in enumerate(HEADERS, start=1):
        cell = ws.cell(5, col, title)
        cell.font = Font(bold=True)
        cell.fill = header_fill

    for i, row in enumerate(ROWS, start=1):
        name, phone, social, province, models, version, payment, expected, status, contacted, result, plate, notes = row
        values = [i, name, phone, social, province, models, version, PRICE.get(first_model(models), ""), payment,
                  expected, status, contacted, result, SALES[0], SALES[1], plate, notes]  # fmt: skip
        for col, value in enumerate(values, start=1):
            cell = ws.cell(5 + i, col, value)
            if isinstance(value, date):
                cell.number_format = "dd/mm/yyyy"
        ws.cell(5 + i, width).alignment = Alignment(wrap_text=True, vertical="top")

    ws.column_dimensions["B"].width = 20
    ws.column_dimensions["Q"].width = 70
    return wb


if __name__ == "__main__":
    build().save(OUT)
    print(f"Wrote {OUT} ({len(ROWS)} customers)")
