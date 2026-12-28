"""Reading and previewing the mock dealer file (ADR-045): no DB, no LLM."""

import io
import json
from datetime import date
from pathlib import Path

import pytest
from openpyxl import Workbook

from src.imports import mapping, normalize, preview, reader

MOCK = Path(__file__).resolve().parents[2] / "src" / "db" / "mock"
CATALOG = [m["name"] for m in json.loads((MOCK / "catalog.json").read_text(encoding="utf-8"))["models"]]


@pytest.fixture(scope="module")
def sheet():
    return reader.read("import_khach_10.xlsx", (MOCK / "import_khach_10.xlsx").read_bytes())


@pytest.fixture(scope="module")
def result(sheet):
    return preview.build(sheet, CATALOG, existing_phones=set())


def _row(result, name):
    return next(r for r in result.rows if r.name == name)


def test_finds_header_below_banner_and_merged_groups(sheet):
    assert sheet.header_row == 5
    assert [n for n, _ in sheet.rows] == list(range(6, 16))


def test_every_mock_row_is_ok(result):
    assert [r.state for r in result.rows] == ["ok"] * 10


def test_columns_are_matched_or_skipped(result):
    fields = {c["header"]: (c["field"], c["matched"]) for c in result.columns}
    assert fields["Họ và tên"] == ("full_name", True)
    assert fields["Zalo / Facebook"] == ("zalo_messenger", True)
    assert fields["STT"] == ("skip", True)
    assert fields["Giá niêm yết"] == ("skip", True)
    assert fields["SĐT TVV"] == ("skip", True)
    assert fields["Biển số xe cũ"] == ("extra", False)


def test_questions_for_unknown_column_and_missing_salutation(result):
    ids = {q["id"] for q in result.questions}
    assert "col:Biển số xe cũ" in ids
    # Notes say "anh An", "chị Bình"… but never name người chấm B, Thắng, Vinh, Mai: ask, do not guess (ADR-003).
    asked = {q["text"] for q in result.questions if q["kind"] == "name"}
    assert asked == {f"{n} gọi là?" for n in ("Lê Hoàng Long", "Vũ Đức Thắng", "Đỗ Quang Vinh", "Bùi Thanh Mai")}
    assert _row(result, "Nguyễn Văn An").salutation == "anh"
    assert _row(result, "Trần Thị Bình").salutation == "chị"


def test_dirty_values_are_cleaned(result):
    long_ = _row(result, "Lê Hoàng Long")  # ALL CAPS, phone stored as a number
    assert long_.contacts == {"phone": "0911000003"}
    assert "Thêm số 0 đầu SĐT" in long_.warnings
    assert _row(result, "Trần Thị Bình").contacts == {"phone": "0911000002", "messenger": "fb.com/binh.tran.90"}
    assert _row(result, "Vũ Đức Thắng").contacts == {"messenger": "fb.com/thang.vu.88"}
    assert _row(result, "Ngô Văn Tú").models == ["VF 8", "VF 9"]
    assert _row(result, "Hoàng Thu Hà").models == ["VF 5"]
    assert _row(result, "Đỗ Quang Vinh").occurred_at == date(2026, 9, 30)  # Excel serial 46295
    assert _row(result, "Lê Hoàng Long").occurred_at == date(2026, 10, 6)  # "6/10/2026", day first


def test_raw_text_has_no_name_or_contact(result):
    raw = _row(result, "Nguyễn Văn An").raw_text
    assert "Ghi chú chi tiết: 02/10: gọi tư vấn lần đầu" in raw
    assert "Trạng thái: Đã lái thử" in raw
    assert "Ngày liên hệ gần nhất: 08/10/2026" in raw
    for leak in ("Nguyễn Văn An", "0911", "Trần Minh", "0988", "689.000.000"):
        assert leak not in raw


def test_answers_change_columns_and_salutation(sheet):
    result = preview.build(sheet, CATALOG, set(), answers={"col:Biển số xe cũ": "skip", "name:8": "anh"})
    assert {c["header"]: c["field"] for c in result.columns}["Biển số xe cũ"] == "skip"
    assert _row(result, "Lê Hoàng Long").salutation == "anh"
    assert "Biển số xe cũ" not in _row(result, "Lê Hoàng Long").raw_text


def test_duplicates_against_db_and_inside_file(sheet):
    result = preview.build(sheet, CATALOG, existing_phones={"0911000001": (77, "Anh An")})
    assert _row(result, "Nguyễn Văn An").state == "duplicate"
    assert "name:6" not in {q["id"] for q in result.questions}


def test_a_row_on_an_existing_phone_asks_to_merge_its_notes(sheet):  # ADR-045
    existing = {"0911000001": (77, "Anh An")}
    asked = next(q for q in preview.build(sheet, CATALOG, existing).questions if q["id"] == "dup:6")
    assert asked["kind"] == "duplicate" and "#77" in asked["text"] and "0911000001" not in asked["text"]
    assert [o["value"] for o in asked["options"]] == ["merge", "skip"]

    merged = _row(preview.build(sheet, CATALOG, existing, answers={"dup:6": "merge"}), "Nguyễn Văn An")
    assert (merged.state, merged.merge_into) == ("merge", 77)
    skipped = _row(preview.build(sheet, CATALOG, existing, answers={"dup:6": "skip"}), "Nguyễn Văn An")
    assert (skipped.state, skipped.merge_into) == ("duplicate", None)


def _xlsx(rows: list[list]) -> bytes:
    wb = Workbook()
    for r in rows:
        wb.active.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_invalid_rows_name_their_reason():
    data = _xlsx([["Họ tên", "SĐT", "Mẫu xe"], ["An", "0911000001", ""], ["", "0911000002", "VF 3"],
                  ["Bình", "", "VF 3"], ["Chi", "0911000001", "VF 5"]])  # fmt: skip
    rows = preview.build(reader.read("x.xlsx", data), CATALOG, set()).rows
    assert [(r.state, r.reason) for r in rows] == [
        ("invalid", "Không có thông tin nhu cầu"),
        ("invalid", "Thiếu tên"),
        ("invalid", "Không có kênh liên lạc"),
        ("ok", None),
    ]


def test_file_without_name_or_contact_column_is_rejected():
    with pytest.raises(reader.NoHeaderError):
        reader.read("x.xlsx", _xlsx([["STT", "Mẫu xe", "Ghi chú"], [1, "VF 3", "hỏi giá"]]))
    with pytest.raises(reader.FileUnsupportedError):
        reader.read("x.pdf", b"%PDF")


def test_month_first_dates_make_us_ask():
    data = _xlsx([["Họ tên", "SĐT", "Mẫu xe", "Ngày liên hệ"], ["An", "0911000001", "VF 3", "10/25/2026"]])
    result = preview.build(reader.read("x.xlsx", data), CATALOG, set())
    assert [q["kind"] for q in result.questions if q["kind"] == "date"] == ["date"]
    answered = preview.build(reader.read("x.xlsx", data), CATALOG, set(), answers={"date:Ngày liên hệ": "mdy"})
    assert answered.rows[0].occurred_at == date(2026, 10, 25)


@pytest.mark.parametrize(
    ("value", "expected"),
    [("0911 000 001", "0911000001"), (911000003, "0911000003"), ("+84 911 000 001", "0911000001"), ("123", None)],
)
def test_phone(value, expected):
    assert normalize.phone(value)[0] == expected


def test_header_key_ignores_accents_and_punctuation():
    assert mapping.key("Tỉnh/Thành") == "tinh thanh"
    assert mapping.match("SĐT") == ("phone", True)
    assert mapping.match("Tình hình") == ("notes", True)
