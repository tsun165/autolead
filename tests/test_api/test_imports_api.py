"""Excel import preview endpoints (ADR-045) against the local Postgres; skipped without DB. No LLM."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.exc import OperationalError

from src.db.models import Import, ImportRow
from src.db.session import SessionLocal
from src.main import app

MOCK = (Path(__file__).resolve().parents[2] / "src" / "db" / "mock" / "import_khach_10.xlsx").read_bytes()
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@pytest.fixture
def client():
    try:
        with SessionLocal() as s:
            s.connection()
    except OperationalError:
        pytest.skip("Postgres not reachable")
    created: list[int] = []
    test_client = TestClient(app)
    test_client.created = created
    yield test_client
    with SessionLocal() as s:  # leave the local DB as we found it
        s.execute(delete(ImportRow).where(ImportRow.import_id.in_(created)))
        s.execute(delete(Import).where(Import.id.in_(created)))
        s.commit()


def _upload(client, data=MOCK, name="import_khach_10.xlsx"):
    res = client.post("/api/v1/imports", files={"file": (name, data, XLSX)})
    if res.status_code == 200:
        client.created.append(res.json()["import_id"])
    return res


def test_upload_returns_preview_with_questions(client):
    job = _upload(client).json()
    assert job["status"] == "preview"
    assert job["header_row"] == 5
    counts = job["counts"]  # rows are ok, or duplicates when the local DB already holds the mock (test_preview checks)
    assert (counts["total"], counts["ok"] + counts["duplicate"], counts["invalid"]) == (10, 10, 0)
    kinds = {q["kind"] for q in job["questions"]}
    # file_seen and duplicate (merge or skip) once the mock was loaded into the local DB
    assert "column" in kinds and kinds <= {"column", "name", "file_seen", "duplicate"}
    assert all(q["answer"] is None for q in job["questions"])
    long_ = next(r for r in job["rows"] if r["name"] == "Lê Hoàng Long")
    assert long_["contact"] == "SĐT ···003"
    assert "Thêm số 0 đầu SĐT" in long_["warnings"]
    assert "override" not in job["columns"][0]


def test_answers_and_mapping_persist(client):
    job = _upload(client).json()
    url = f"/api/v1/imports/{job['import_id']}"
    res = client.put(url, json={"answers": {"col:Biển số xe cũ": "skip"}, "mapping": {"Tỉnh/Thành": "extra"}})
    assert res.status_code == 200
    again = client.get(url).json()
    assert next(q for q in again["questions"] if q["id"] == "col:Biển số xe cũ")["answer"] == "skip"
    fields = {c["header"]: c["field"] for c in again["columns"]}
    assert fields["Biển số xe cũ"] == "skip"
    assert fields["Tỉnh/Thành"] == "extra"


def test_bad_answer_is_rejected(client):
    job = _upload(client).json()
    url = f"/api/v1/imports/{job['import_id']}"
    assert client.put(url, json={"answers": {"col:Biển số xe cũ": "delete"}}).json()["error"] == "invalid_request"
    assert client.put(url, json={"mapping": {"Không có cột này": "notes"}}).status_code == 422


def test_same_file_after_a_load_asks_first(client):
    first = _upload(client).json()
    with SessionLocal() as s:  # pretend the first batch was loaded
        s.get(Import, first["import_id"]).status = "done"
        s.commit()
    second = _upload(client).json()
    seen = next(q for q in second["questions"] if q["kind"] == "file_seen")
    assert [o["value"] for o in seen["options"]] == ["continue", "cancel"]


def test_upload_errors(client):
    assert _upload(client, b"%PDF", "a.pdf").json()["error"] == "file_unsupported"
    assert _upload(client, b"STT,Ghi chu\n1,abc\n", "a.csv").json()["error"] == "no_header"
    assert _upload(client, b"x" * 1_000_001, "a.csv").json()["error"] == "file_too_large"
    assert client.get("/api/v1/imports/999999").status_code == 404


def test_csv_upload(client):
    csv = "Họ và tên,Số điện thoại,Dòng xe quan tâm,Ghi chú\nNguyễn Văn Test,0911999001,VF 3,anh Test hỏi giá\n"
    job = _upload(client, csv.encode("utf-8-sig"), "khach.csv").json()
    assert job["rows"][0]["state"] == "ok"
    assert job["questions"] == []
