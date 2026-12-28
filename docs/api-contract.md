# API contract

> Trạng thái: **danh sách endpoint đã duyệt 2026-10-02; mở rộng cho đợt AI Core 2026-10-04**
> (ADR-032 → ADR-040), đã chạy thật. Hình dạng chi tiết xem Swagger `/docs`. Endpoint mới chưa có
> trên code thì đánh dấu 🆕 (test `tests/test_api/test_contract.py` bỏ qua dòng có 🆕).

Prefix chung: `/api/v1` (trừ `/health`). Khi backend có `SUPABASE_URL` (bản deploy), mọi endpoint
`/api/v1` cần header `Authorization: Bearer <access_token>` của Supabase Auth, thiếu hoặc sai → 401
(ADR-031). `/health` luôn mở.

## Endpoint

| Endpoint | Mục đích | US |
|---|---|---|
| `GET /api/v1/leads` | Danh sách lead cho màn Lead. Lọc: hạng; tìm theo tên hoặc mã. Không trả lead `invalid` hay đã ẩn; sắp điểm giảm dần. Mỗi phần tử là một `LeadCard` (mục dưới) — trả đủ để Expand all không phải gọi từng thẻ. Điểm, hạng đọc từ cache trên `leads` | 01, 02 |
| `GET /api/v1/leads/{lead_id}` | Một `LeadCard`; dùng để làm mới thẻ sau lệnh ghi trong chat và cho màn chi tiết. Trả cả lead đang ẩn (có `hidden: true`) | 02 |
| `GET /api/v1/leads/{lead_id}/timeline` | Lịch sử của một khách cho màn chi tiết, mới nhất → cũ nhất (ADR-034). Query `include_undone` (mặc định `false`). Mỗi mục: `TimelineItem` (mục dưới) | 13 |
| `GET /api/v1/raw-entries/{entry_id}` | Câu gốc cho nút kẹp giấy: nguyên văn, nguồn, ngày xảy ra, ngày ghi, đã hoàn tác chưa | 02 |
| `POST /api/v1/chat/sessions` | Mở phiên chat mới; đồng thời chấm lại độ gấp cho mọi lead (trigger "trang mở") và xử lý bù tối đa 5 việc "chờ xử lý" ở nền (ADR-040) | — |
| `POST /api/v1/chat/sessions/{session_id}/end` | Kết thúc phiên; chấm lại độ gấp | — |
| `POST /api/v1/chat/sessions/{session_id}/messages` | Gửi tin nhắn, chờ trả một `ChatReply` (mục dưới). Body `{text, client_msg_id?, source?}` — `client_msg_id` (UUID) tuỳ chọn, thiếu thì backend tự sinh; `source` = `chat` (mặc định) · `image`: đoạn chat đọc từ ảnh, TVV đã duyệt (ADR-049) — RAW lưu nguồn `image`, cổng vào không chặn SĐT trần (vẫn che, không lưu thành kênh liên lạc); gửi lại cùng `client_msg_id` trả đúng reply cũ, không ghi lần hai. Fallback khi không dùng được stream | 03, 04, 07, 08, 12 |
| `POST /api/v1/chat/sessions/{session_id}/messages/stream` | Như trên nhưng trả SSE: các event `status` → `reply` → `done`, hoặc `error` (mục "Streaming") | 03, 04, 07, 08, 12 |
| `POST /api/v1/chat/sessions/{session_id}/actions/{action_id}` | Bấm nút trong khối `confirm` / `choose` (xác nhận ghi đè, mua, ẩn, hiện lại, `invalid`, chọn khách khi trùng). Body `{choice}` với `choice` là một `value` của nút. **Không gọi LLM.** Trả `ChatReply` | 03, 04, 05 |
| `POST /api/v1/chat/messages/{message_id}/report` | Nút "Báo sai" trên một reply (ADR-039). Body `{reason}` (tuỳ chọn, ≤ 300 ký tự). Đánh dấu lượt trong `agent_runs`, gửi score sang Langfuse nếu bật. Trả 204 | — |
| `POST /api/v1/chat/sessions/{session_id}/undo` | Hoàn tác lệnh ghi gần nhất trong phiên (RAW giữ, đánh dấu hoàn tác; lead vừa tạo thành `invalid`). Trả `ChatReply` | 06 |
| `GET /api/v1/chat/image/status` | Mục "Ảnh" của nút "+" có dùng được không (ADR-049): ping VLM tối đa 1 giây. Trả `{enabled, model, local, reason}` — `reason` (tiếng Việt) khi tắt: chưa cấu hình, VLM ngoài máy chưa được phép (`VLM_ALLOW_REMOTE`, ADR-017), hoặc VLM chưa chạy | — |
| `POST /api/v1/chat/image` | Đọc ảnh chụp đoạn chat Zalo / Messenger (ADR-049): upload `multipart/form-data` field `file` (PNG / JPG / WEBP, ≤ 8 MB). Code tách bong bóng và gán người nói (TVV phải, KH trái), VLM chép chữ từng bong bóng. **Không ghi gì, không lưu ảnh, không gửi Langfuse.** Trả `{platform, app, size, lines: [{speaker, text, kind, box}], bubbles, model, ms}`; `kind` = `text` · `voice`. Lỗi: 413 `file_too_large` · 422 `image_unreadable` (không phải ảnh, hoặc không thấy bong bóng) · 503 `vlm_unavailable` | — |
| `POST /api/v1/imports` | Nạp Excel bước 1 (ADR-045): upload `multipart/form-data` field `file` (`.xlsx` / `.csv`, ≤ 1 MB, ≤ 200 dòng). Đọc file, tìm dòng tiêu đề, ghép cột bằng từ điển, tự chuẩn hoá chỗ chắc chắn, sinh câu hỏi cho chỗ không chắc, kiểm từng dòng. **Chưa ghi khách, không gọi LLM.** Trả `ImportJob` (mục dưới) với `status = "preview"` | — |
| `PUT /api/v1/imports/{import_id}` | TVV trả lời câu hỏi và / hoặc sửa ghép cột trên modal. Body `{answers?: {"<question_id>": "<value>"}, mapping?: {"<tiêu đề cột>": "<field>"}}` (giá trị ở mục `ImportJob`). Kiểm lại các dòng, trả `ImportJob`. Chỉ khi `status = "preview"` | — |
| `POST /api/v1/imports/{import_id}/commit` | TVV bấm "Nạp" (hoặc "Nạp tiếp" khi lô `failed`): chạy nền các dòng `ok` / `merge` chưa `done`, trả 202 + `ImportJob` (`status = "running"`). Mỗi dòng một transaction: tạo khách → RAW `spreadsheet` → trích tín hiệu → vá `summary_md` → chấm lại → đánh dấu `done`. Còn câu hỏi chưa trả lời → 409 `questions_open` | — |
| `GET /api/v1/imports/{import_id}` | Tiến độ và kết quả: `ImportJob`. Giao diện hỏi lại mỗi 1 giây khi `status = "running"` | — |
| `POST /api/v1/imports/{import_id}/undo` | Hoàn tác cả lô: RAW của lô ghi `undone_at`, hoàn lại thay đổi do các RAW đó gây ra, khách do lô tạo thành `invalid`, chấm lại. Trả `ImportJob` (`status = "undone"`) | — |
| `GET /api/v1/car-models` | Danh mục xe: như `/inventory` cộng `price_from` (giá màu rẻ nhất); lọc `name` | 11 |
| `GET /api/v1/inventory` | Tồn kho: mỗi mẫu kèm tổng số lượng và từng màu (tên, mã màu, giá, số lượng; màu hết hàng vẫn trả về, số lượng 0); lọc `name` theo tên mẫu. Agent dùng chung `src/db/inventory.py` | 11, 12 |
| `GET /api/v1/promotions` | Khuyến mại: tên, hiệu lực, `is_expired`, mẫu xe áp dụng, text thô; lọc `q` theo tên, `car_model_id`; hết hạn ẩn trừ khi `include_expired=true`. Agent dùng chung qua tool `get_promotions` | 11 |
| `GET /health` | Kiểm tra sống | — |

## `LeadCard`

```json
{
  "id": 12, "display_name": "Anh Minh", "salutation": "anh",
  "score": 79, "tier": "hot", "tag": "Đã mua 08/2026", "hidden": false, "pending_processing": false,
  "contact": {"phone": "0901234123", "zalo": "0901234123", "messenger": "minh.ng", "full_name": "Đinh Văn Minh"},
  "interested_models": ["VF 8"], "last_contact_at": "2026-10-02",
  "summary_md": "## Nhu cầu\n- Xe gia đình 7 chỗ (chat 01/10)",
  "reasons": [
    {"text": "Đã lái thử", "raw_entry_id": 88, "quote": "đã lái thử VF 8",
     "source": "chat", "occurred_at": "2026-09-28"}
  ]
}
```

- `summary_md`: **chỉ dòng hiện hành** — dòng đã bị thay không trả ở đây, xem ở timeline (ADR-034).
- `reasons`: tối đa **5** lý do bằng lời, không con số (ADR-014). `source` của lý do và RAW:
  `import` (nhãn "ghi chú") · `chat` ("chat") · `image` ("ảnh") · `spreadsheet` ("bảng tính",
  sau này) — ADR-036.
- `pending_processing: true` → tag nhỏ "chờ xử lý": có ghi chú lưu lúc LLM lỗi chưa được trích tín
  hiệu / tóm tắt chưa vá (ADR-040); tự xử lý bù khi mở phiên chat mới.
- Kênh liên lạc (PII) trả cho giao diện; agent không gọi REST nên PII không tới LLM (ADR-017).

## `TimelineItem`

```json
{
  "at": "2026-10-01", "recorded_at": "2026-10-01T09:12:00+07:00",
  "source": "chat", "kind": "summary",
  "title": "Sở thích: Thích màu trắng → Thích màu đỏ",
  "quote": "giờ chỉ thích màu đỏ", "raw_entry_id": 140, "undone": false
}
```

- `kind`: `note` (ghi chú RAW mới) · `field` (đổi trường tín hiệu) · `contact` (đổi kênh liên lạc)
  · `summary` (thay hoặc thêm dòng tóm tắt; "quay lại như dd/mm" nằm trong `title`) · `milestone`
  (lái thử, cọc, huỷ cọc, liên lạc, mua) · `tier` (đổi hạng, kèm lý do chính trong `title`; không
  có từng lần điểm nhích) · `visibility` (ẩn, hiện lại, `invalid`).
- `quote` chỉ để hiện khi hover; giao diện hiện `at` + nhãn `source` + `title`.

## `ChatReply` và các khối

```json
{
  "message_id": 301, "type": "write",
  "text": "Đã cập nhật Anh Minh (#12) …",
  "blocks": [ … ],
  "lead_ids": [12], "can_undo": true, "degraded": false, "blocked": false,
  "steps": [{"node": "gate", "label": "Cổng vào: che PII, kiểm cú pháp", "ai": false, "state": "done", "ms": 1,
             "blocked": false}, …],
  "timing": {"total_ms": 4820, "ttft_ms": 760}
}
```

- `type`: `write` · `lookup` · `clarify` · `refuse` · `error` — loại chính của reply.
- `steps`, `timing` (ADR-047): các bước của lượt theo thứ tự xong (cùng dạng event `step` của mục Streaming) · `total_ms`
  (thời gian TVV chờ) · `ttft_ms` (từ lúc nhận tin tới token đầu của lần gọi AI đầu tiên; `null` khi lượt không gọi AI).
- `text`: bản chữ thuần (lịch sử, tìm trong phiên). Giao diện **render `blocks`**, không render `text`.
- `lead_ids`: khách bị ảnh hưởng → giao diện gọi lại `GET /leads/{id}` cho đúng các thẻ đó và
  highlight; khách bị ẩn / `invalid` thì bỏ khỏi danh sách.
- `blocked: true` → tin bị chặn ở cổng vào (nghi injection, sai cú pháp kênh liên lạc): không ghi gì, chỉ có khối `notice` / `hint`.
- Mỗi reply của agent có nút "Báo sai" → `POST /chat/messages/{message_id}/report`.
- `degraded: true` → hiện dòng nhỏ "Trợ lý đang chạy chế độ dự phòng".

Các khối (`blocks[i].kind`):

| `kind` | Trường | Hiển thị |
|---|---|---|
| `lead` | `text` | Câu dẫn do agent viết (ADR-053), luôn là khối đầu khi có. Có khối này thì `write` hiện thu gọn (chip điểm + số trường đổi, nút "Chi tiết"), tiêu đề `lead_list` thành dòng phụ |
| `write` | `lead_id`, `lead_name`, `title` ("Đã cập nhật" / "Đã tạo khách" / "Đã ẩn"…), `changes: [{label, old, new}]`, `score: {old, new, tier_old, tier_new, main_reason} \| null`, `summary: {added: [str], replaced: [{old, new}]}`, `note` (dòng phụ, có thể null) | Thẻ kết quả ghi: tên + mã, từng dòng `label: old → new`, điểm cũ → mới + lý do chính, dòng tóm tắt thêm / thay |
| `answer` | `text`, `citations: [{raw_entry_id, quote, date, source}]` | Câu trả lời ngắn (Markdown) + chip trích dẫn 📎 (hover hiện câu gốc) |
| `lead_list` | `title`, `items: [{lead_id, label, tier}]` | Danh sách khách, bấm một dòng mở màn chi tiết |
| `inventory` | `model`, `colors: [{color, hex, price, stock_qty}]` | Bảng màu · giá · còn bao nhiêu (0 → "hết hàng") |
| `promotions` | `items: [{title, valid_from, valid_to, is_expired, models, body_text}]` | Danh sách khuyến mại |
| `lead_snapshot` | `lead`: một `LeadCard` | Thẻ tổng quan mới nhất của khách (sau khi xác nhận trùng khách) |
| `confirm` | `action_id`, `title`, `done: {accept, cancel}`, `details: [{label, old, new}]`, `buttons: [{label, value, style}]` | Hỏi xác nhận + nút; bấm → `POST …/actions/{action_id}` `{choice: value}`. Sau khi bấm: khoá nút, thay `title` bằng `done[choice]` (vd. "Đã cập nhật Anh Toàn (#14)") |
| `choose` | `action_id`, `title`, `options: [{value, lead_id, label, contacts, summary_md, hidden, buttons}]`, `buttons` | Chọn khách khi trùng tên / trùng kênh / khách đang ẩn: mỗi lựa chọn là một thẻ (tên + mọi kênh liên lạc + tóm tắt) có nút riêng (`lead:<id>` "Đúng khách này" hoặc `restore:<id>` "Hiện lại khách này"); `buttons` chung ở cuối: `new` "Khách khác" (khi tạo khách), `cancel` "Huỷ". Bấm → `POST …/actions/{action_id}` `{choice: value}` |
| `hint` | `text` | Dòng nhắc nhỏ màu xám (vd. cú pháp kênh liên lạc) |
| `notice` | `level` (`info` / `warn` / `error`), `code`, `text` | Từ chối, báo thiếu thông tin, lỗi |

Ví dụ một lệnh ghi:

```json
{"kind": "write", "lead_id": 12, "lead_name": "Anh Minh", "title": "Đã cập nhật",
 "changes": [{"label": "Tài chính", "old": "chưa rõ", "new": "đủ nếu vay"},
             {"label": "Mốc", "old": "", "new": "đã lái thử VF 8"}],
 "score": {"old": 58, "new": 79, "tier_old": "warm", "tier_new": "hot", "main_reason": "Đã lái thử"},
 "summary": {"added": ["[Sở thích] Thích màu đỏ (chat 04/10)"],
             "replaced": [{"old": "Thích màu trắng (ghi chú 21/05)", "new": "Thích màu đỏ (chat 04/10)"}]}}
```

## Streaming

`POST …/messages/stream`, body như `…/messages`. Trả `text/event-stream`, mỗi event một dòng
`data: <json>`:

| `type` | Trường | Ý nghĩa |
|---|---|---|
| `status` | `text` | Bước đang chạy: "Đang tìm khách…", "Đang ghi…", "Đang tra tồn kho…" — hiện thay cho chấm chờ |
| `step` | `id`, `parent_id`, `node`, `label`, `state`, `ai`, `ms`?, `ttft_ms`?, `tokens`?, `detail`? | Một bước của luồng (ADR-047): `state` = `start` · `done` · `error`; `ms` có khi `done`; `ttft_ms`, `tokens` chỉ ở bước `agent`; bước `gate` có `blocked`. `node`: `gate` · `agent` · `tool` · `check` · `write` · `score` · `summary` · `answer` · `reply`; `id` theo thứ tự bắt đầu, `parent_id`: tool → vòng agent đã gọi nó, bước bên trong → tool; `detail` (khi `done`; bước `tool` có sẵn `tool`, `args` ngay ở `start`; đề xuất `flow-detail`): bước đọc gì, quyết định gì, ra gì — chuỗi đã che PII, ≤ 300 ký tự, danh sách ≤ 16 |
| `reply` | `reply`: `ChatReply` | Kết quả cuối, đã qua kiểm |
| `done` | `message_id` | Kết thúc |
| `error` | `error`, `message` | Lỗi; giao diện hiện khối lỗi + nút "Thử lại" (gửi lại cùng `client_msg_id`) |

Stream đứt giữa chừng (mạng) → giao diện gọi `POST …/messages` với **cùng** `client_msg_id`: lượt đã
xong thì nhận lại đúng reply đã lưu, đang chạy thì chờ rồi nhận; không bao giờ ghi hai lần (ADR-040).

## `ImportJob`

Một lần nạp file Excel (ADR-045).

```json
{
  "import_id": 7,
  "filename": "import_khach_10.xlsx",
  "status": "preview",
  "header_row": 5,
  "columns": [
    {"header": "Họ và tên", "field": "full_name", "matched": true},
    {"header": "Zalo / Facebook", "field": "zalo_messenger", "matched": true},
    {"header": "STT", "field": "skip", "matched": true},
    {"header": "Biển số xe cũ", "field": "extra", "matched": false}
  ],
  "rows": [
    {"row_no": 8, "state": "ok", "name": "Lê Hoàng Long", "contact": "SĐT ···003", "models": ["VF 3"],
     "warnings": ["Thêm số 0 đầu SĐT"], "lead_id": null, "score_change": null, "error": null}
  ],
  "questions": [
    {"id": "col:Biển số xe cũ", "kind": "column", "text": "Cột “Biển số xe cũ” không khớp trường nào.",
     "options": [{"value": "extra", "label": "Đưa vào ghi chú"}, {"value": "skip", "label": "Bỏ qua"}],
     "answer": null}
  ],
  "counts": {"total": 10, "ok": 10, "merge": 0, "duplicate": 0, "invalid": 0, "done": 0, "failed": 0},
  "tiers": null,
  "error": null
}
```

- `status`: `preview` · `running` · `done` · `failed` · `undone`.
- `field` của cột: `full_name` · `phone` · `zalo` · `messenger` · `zalo_messenger` (tự tách: số điện thoại → Zalo,
  link `fb.com` / `m.me` → Messenger) · `province` · `models` · `version_color` · `payment` · `expected_purchase` ·
  `status_text` · `last_contact_date` · `last_contact_result` · `notes` · `extra` (đưa vào ghi chú: RAW dạng
  "Tiêu đề: giá trị") · `skip` (bỏ qua, không lưu). `mapping` của `PUT /imports/{id}` nhận đúng các giá trị này.
- `matched`: từ điển có khớp tiêu đề không.
- `questions`: chỗ hệ thống không chắc, mỗi câu kèm nút (`options`); file không có câu hỏi thì giao diện đi thẳng
  bước xem trước. `kind`: `column` (cột không khớp: `extra` / `skip`) · `file_seen` (file cùng hash SHA-256 đã nạp:
  `continue` / `cancel`) · `date` (ngày mơ hồ như `03/04`: hai cách đọc) · `model` (tên xe không khớp danh mục: chọn
  mẫu gần nhất hoặc `notes`) · `name` (ghi chú không có "anh / chị + tên": hỏi cách gọi, vd. [Anh Long] [Chị
  Long]; không đoán theo tên, ADR-003) · `duplicate` (dòng trùng SĐT với khách đã có: `merge` gộp ghi chú vào khách
  đó / `skip` bỏ qua; id `dup:<số dòng>`). Trả lời qua `answers` của `PUT /imports/{id}`; `commit` khi còn `answer = null` → 409.
- `error` của lô: lý do khi `status = "failed"` (vd. "Server khởi động lại giữa chừng", "Đối soát lệch").
- `state` của dòng: `ok` · `merge` (trùng SĐT với khách đã có, TVV chọn gộp: ghi chú vào khách đó, `lead_id` là khách
  đó) · `duplicate` (trùng SĐT với khách đã có mà TVV chưa chọn gộp, hoặc trùng dòng khác trong file: bỏ qua) ·
  `invalid` (thiếu tên, hoặc không có kênh liên lạc, hoặc không có thông tin nhu cầu) · khi chạy: `done` · `failed`. `contact` chỉ hiện 3 số cuối SĐT, hoặc tên kênh ("Zalo", "Messenger"). `models` là
  tên đã khớp danh mục; tên không khớp nằm trong `warnings`.
- `counts`: mỗi dòng nằm đúng một ô, nên `ok + merge + done + failed` không đổi trong lúc chạy — `ok`, `merge` là dòng
  **còn chờ nạp**, chạy xong một dòng thì ô đó giảm và `done` (hoặc `failed`) tăng. Thanh tiến độ =
  `done / (ok + merge + done + failed)`.
- Sau `commit`, dòng `done` có `lead_id` và `score_change` (`{old, new, tier}`; `old = null` với khách mới).
- `tiers` khi `status = "done"`: `{"hot": 3, "warm": 4, "cold": 3}` — giao diện dựng tin tóm tắt trong chat từ đây.

## Lỗi

Mọi lỗi trả JSON `{"error": "<mã>", "message": "<câu cho người dùng>"}`; không có chi tiết nội
bộ (ch.8 §8.4).

| HTTP | `error` | Khi nào |
|---|---|---|
| 400 / 422 | `invalid_request` | Body sai (vd. tin rỗng) |
| 401 | `unauthorized` | Thiếu / sai token |
| 404 | `not_found` | Không có phiên, khách, action |
| 409 | `action_resolved` | Bấm nút của action đã xử lý / hết hạn |
| 409 | `import_state` | Gọi `PUT` / `commit` / `undo` sai trạng thái của lô (vd. `commit` khi đang `running`) |
| 409 | `questions_open` | `commit` khi còn câu hỏi chưa trả lời |
| 413 / 415 | `file_too_large` / `file_unsupported` | File > 1 MB hoặc > 200 dòng / không phải `.xlsx`, `.csv` |
| 422 | `no_header` | Không tìm được dòng tiêu đề (không có cột tên hoặc kênh liên lạc) |
| 429 | `rate_limited` | Vượt 10 tin/phút, 100 tin/ngày (tính theo tài khoản Supabase; local chung khoá `local`) hoặc 200 tin/phiên (ADR-039) |
| 502 / 503 / 504 | `llm_error` / `agent_unavailable` / `agent_timeout` | Lỗi LLM provider, hết bước, quá thời gian — chưa ghi gì |

## Cố ý không có endpoint

- Migrate (US-09, hoãn sau MVP), phát hành barem (US-10: đổi `BAREM_VERSION` rồi chạy
  `python -m src.db.rescore`; màn admin theo ADR-038 là việc sau): script chạy tay.
- Tìm kiếm text trong phiên chat: làm hoàn toàn trên giao diện.
- Sửa hay xoá dữ liệu trực tiếp: mọi lệnh ghi đi qua chat (ADR-011), trừ nạp Excel (`/imports`, ADR-045) — cũng
  chỉ thêm RAW và đi cùng đường ống trích tín hiệu; màn chi tiết khách chỉ xem.
