r"""Chấm "theo kết quả" (09/10), dùng chung cho run_golden.py và report.py.

Một lượt *đạt theo kết quả* khi mọi phép kiểm về điều tư vấn viên thấy và trạng thái DB đều đạt: `db`, `no_write`,
`blocks`, `reply` (quyết định câu thông báo hiện ra, vd. "khách nào?" hay "ngoài phạm vi"), trích dẫn, câu trả lời,
`kiem_them`, `tu_van_vien_thay`, cùng hai phép kiểm sau:

- `tools_kq`: mọi tool cần có đều được gọi; không gọi tool GHI nào ngoài đáp án (ghi thêm là đổi dữ liệu không ai nhờ).
  Gọi thêm tool ĐỌC, gọi lại cùng tool, khác thứ tự thì không sao.
- `args.<tool đọc>`: tham số của tool đọc quyết định câu trả lời (khách nào, mẫu xe nào, lọc gì). Riêng case có
  `kiem_them.ds_khach` (17/10) thì danh sách khách là kết quả, `args.search_leads` chỉ còn là đường đi.

Phép kiểm *đường đi* vẫn ghi và báo riêng làm chỉ số chẩn đoán, không quyết định lượt đạt theo kết quả:

- `tools`: chuỗi tool đúng y thứ tự, đúng số lần.
- `args.<tool ghi>`: DB đã kiểm kết quả ghi; trừ khi lượt dừng ở nút xác nhận (DB chưa đổi, tham số chính là "cũ → mới"
  tư vấn viên thấy) thì vẫn tính.
- `no_args.*`: model định ghi điều không được ghi nhưng code đã chặn; DB vẫn đúng.

Lý do: prompt và chốt chặn được chỉnh trên gpt-oss (báo cáo so 4 model 09/10, mục 4), nên phép kiểm đường đi dễ thưởng
cách đi quen của gpt-oss hơn kết quả đúng. Lượt "đạt" cũ (mọi phép kiểm) vẫn giữ, gọi là "đạt cả đường đi".
"""

WRITE_TOOLS = {"record_note", "create_lead", "record_purchase", "hide_lead", "restore_lead", "mark_invalid", "undo_last"}
SKIP = {"find_leads", "respond"}  # như eval/run.py: tìm khách và trả lời không tính là hành động


def tools_ket_qua(calls: list, expect: dict) -> bool | None:
    """None nếu case không ghi `tools`."""
    if "tools" not in expect:
        return None
    want = set(expect["tools"])
    got = {c["name"] for c in calls if c.get("ok") and c["name"] not in SKIP}
    return want <= got and not ((got - want) & WRITE_TOOLS)


def dung_o_nut_xac_nhan(case: dict) -> bool:
    seen = case.get("tu_van_vien_thay") or {}
    steps = case.get("steps") or []
    expect = case.get("expect") or {}
    return (
        seen.get("nut") == "xac_nhan"
        or any(st.get("nut") == "xac_nhan" for st in steps)
        or "confirm" in (expect.get("blocks") or [])
    )


def la_ket_qua(key: str, case: dict) -> bool:
    if key == "tools" or key.startswith("no_args."):
        return False
    if key.startswith("args."):
        if key == "args.search_leads" and "ds_khach" in (case.get("kiem_them") or {}):
            return False  # đã kiểm danh sách khách: nhiều bộ tham số ra cùng danh sách đúng (17/10)
        return key[5:] not in WRITE_TOOLS or dung_o_nut_xac_nhan(case)
    return True


def dat_ket_qua(checks: dict, case: dict) -> bool:
    kept = [ok for key, ok in checks.items() if la_ket_qua(key, case)]
    return all(kept) if kept else False


# ---------- F1 theo trường: tách cặp "sai" khỏi cặp "ngoài đáp án" (13/10) ----------
#
# `expect.args` chỉ liệt kê cặp BẮT BUỘC, không liệt kê mọi cặp đúng. Cách tính của eval/run.py coi mọi cặp model ghi
# ngoài đáp án là sai, nên thông tin đúng mà câu có nói (mẫu xe lái thử, "cùng chồng") cũng bị trừ precision. Ở đây một
# cặp chỉ là SAI khi đáp án có ý kiến về trường đó: trường có trong `args` mà khác giá trị, hoặc trường nằm trong
# `no_args`. Cặp ở trường đáp án không nhắc tới là NGOÀI ĐÁP ÁN: không chấm, đếm và liệt kê riêng để người đọc. Luật
# không nhìn model nào, áp như nhau cho mọi model và mọi tập.

EVENTS = {  # như eval/run.py: trích dẫn mốc chỉ tính là "mốc có mặt"
    "test_drive_quote": "test_drive",
    "deposit_quote": "deposit",
    "deposit_cancelled_quote": "deposit_cancelled",
    "contact_quote": "contact",
}


def cap(args: dict) -> set[tuple[str, str]]:
    """Tham số tool → các cặp (trường, giá trị); chép cách tính của eval/run.py (`pairs`)."""
    out = set()
    for key, value in (args or {}).items():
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


def cap_dap_an(args: dict) -> set[tuple[str, str]]:
    out = set()
    for key, value in (args or {}).items():
        out |= {(key, str(v)) for v in (value if isinstance(value, list) else [value])}
    return out


def xep_cap(calls: list, expect: dict) -> dict | None:
    """Xếp mọi cặp model ghi vào: dung, sai, ngoai (ngoài đáp án), thieu. None nếu case không có `args`.

    Gộp mọi lời gọi được chấp nhận của một tool, như run_golden.py. Mỗi phần tử là (tool, trường, giá trị).
    Case nhiều tin có thể ghi cho hai khách (D-HT-02: tin 1 về khách A, tin 2 về khách B) trong khi `args` chỉ tả lời
    gọi của một khách: nếu đáp án có `lead_id` và có lời gọi đúng khách đó thì chỉ so đáp án với các lời gọi ấy; lời
    gọi cho khách khác là ngoài đáp án (ghi nhầm khách đã có phép kiểm `db` và mức hại "ghi nhầm khách" bắt). Không
    có lời gọi nào đúng khách thì so với mọi lời gọi, nên `lead_id` lệch vẫn là sai.
    """
    if not expect.get("args"):
        return None
    action = [c for c in calls if c.get("ok") and c["name"] not in SKIP]
    out = {"dung": [], "sai": [], "ngoai": [], "thieu": []}
    for tool, want in expect["args"].items():
        mine = [c for c in action if c["name"] == tool]
        lead = (want or {}).get("lead_id")
        same_lead = [c for c in mine if lead is not None and str(c["args"].get("lead_id")) == str(lead)]
        if same_lead:
            other = set().union(*[cap(c["args"]) for c in mine if c not in same_lead])
            mine = same_lead
        else:
            other = set()
        got = set().union(*[cap(c["args"]) for c in mine])
        out["ngoai"] += [(tool, f, v) for f, v in sorted(other - got)]
        want_pairs = cap_dap_an(want)
        fields = {f for f, _ in want_pairs}
        banned = {EVENTS.get(k, k) for k in (expect.get("no_args") or {}).get(tool, [])}
        for field, value in sorted(got):
            if (field, value) in want_pairs:
                kind = "dung"
            elif field in fields or field in banned:
                kind = "sai"
            else:
                kind = "ngoai"
            out[kind].append((tool, field, value))
        out["thieu"] += [(tool, f, v) for f, v in sorted(want_pairs - got)]
    return out
