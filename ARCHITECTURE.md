# Kiến trúc AutoLead

> Trạng thái: **kiến trúc tổng thể và data model đã duyệt 2026-10-02; deploy đã chốt (ADR-029);
> thiết kế lại agent đợt AI Core 2026-10-04 (ADR-032 → ADR-039)**. Sản phẩm làm gì: `docs/spec/`.
> Vì sao chọn: `docs/decisions/`. File này mô tả đích.
>
> **Người chấm / mentor:** đọc bản dễ hiểu ở [`docs/architecture_diagram.md`](docs/architecture_diagram.md).
> File này là bản chi tiết cho người phát triển.

## Tổng quan

Web app desktop hai màn hình: Lead (danh sách lead chỉ xem, thẻ mở rộng tại chỗ) và Danh
mục (xe theo màu, giá, tồn kho · khuyến mại), cộng sidebar chat bên phải dùng chung
(wireframe: `docs/diagrams/ui-wireframe.md`). Backend
FastAPI chứa chat agent ReAct, một đường ống xử lý text dùng chung cho chat, ảnh và migrate
(ADR-011), và lõi chấm điểm lai (barem có phiên bản + LLM chỉnh ±k, ADR-006 — phần ±k mới thiết
kế, ADR-033). **Phân tầng (ADR-032):** LLM chỉ suy luận — chọn tool, điền param, kết thúc bằng
`respond`; backend làm nghiệp vụ — chạy tool (guardrail bằng code), ghi DB, chấm điểm, soạn reply
thành khối (ADR-037); frontend chỉ hiển thị. Agent không ghi thẳng vào DB và không nói thẳng với
người dùng. Danh sách lead, màn chi tiết và Danh mục đọc thẳng từ DB, không gọi LLM.

## Sơ đồ thành phần

```mermaid
graph TB
    subgraph FE["Frontend (React) — chỉ hiển thị"]
        L["Màn Lead · thẻ mở rộng"]
        D["Màn chi tiết khách (overlay)<br/>timeline"]
        K["Màn Danh mục"]
        W["Sidebar chat<br/>render khối · SSE"]
    end
    subgraph BE["Backend FastAPI"]
        API["REST + SSE<br/>auth · rate limit · client_msg_id"]
        subgraph CS["Chat service (nghiệp vụ)"]
            GI["Cổng vào<br/>che PII · cú pháp kênh · chặn injection"]
            LOOP["Vòng ReAct ≤ 6 bước"]
            RC["Soạn reply thành khối<br/>che PII output · audit agent_runs"]
        end
        TL["Tools — guardrail trong code<br/>find · create · note · contact · purchase<br/>hide · restore · invalid · ask · search<br/>inventory · promotions · undo · respond"]
        DOM["Domain: writes · reads · scoring · summary"]
        GW["LLM gateway<br/>vai trò agent / json / judge / import · fallback · tracing"]
    end
    DB[("Postgres<br/>lead · RAW · lịch sử · điểm · danh mục<br/>chat · chat_actions · agent_runs")]
    LLM(["LLM provider (FPT, …)<br/>chỉ nhận text đã che PII"])
    LF(["Langfuse (tuỳ chọn)"])
    CFG[/"Barem có phiên bản"/]
    L & D & K & W --> API
    API --> GI --> LOOP --> RC
    LOOP <--> GW
    LOOP --> TL --> DOM --> DB
    DOM --> CFG
    GW --> LLM
    GW -.-> LF
    API --> DB
```

## Luồng chính: tư vấn viên kể thông tin về khách

```mermaid
sequenceDiagram
    participant S as Tư vấn viên
    participant B as Backend
    participant L as LLM
    participant D as DB
    S->>B: "anh Minh mã 12 vay được 70%, Zalo [0988 111 222]" (SSE)
    B->>B: cổng vào: che kênh liên lạc, kiểm cú pháp, chặn injection
    B-->>S: status "Đang hiểu câu…"
    B->>L: tin đã che + tool schema
    L->>B: record_note(lead_id=12, finance=enough_with_loan, quote="vay được 70%")
    B->>B: tool kiểm: khách nêu trong tin · trích dẫn có thật · từ khoá khớp
    B->>D: lưu RAW, đổi trường (+ lịch sử), kênh Zalo, chấm lại
    B->>L: vá summary_md (vai trò json)
    L->>B: respond(kind=write)
    B->>D: agent_runs (model, tool call, guardrail, độ trễ)
    B-->>S: reply: khối write (cũ → mới, điểm 58 → 79) + Hoàn tác
```

## Thành phần

| Thành phần | Vai trò | Ghi chú |
|---|---|---|
| Frontend | Landing, màn đăng nhập, tour lần đầu (ADR-044), màn Lead (thẻ mở rộng tại chỗ), màn chi tiết khách (overlay + timeline, US-13), màn Danh mục, sidebar chat render khối qua SSE (ADR-037) có tìm kiếm trong phiên, trang `/privacy`, menu tài khoản ở avatar (đăng xuất, xem lại hướng dẫn), modal nạp Excel (ADR-045), panel "Luồng AI" theo bước (ADR-047), modal đọc ảnh chụp đoạn chat (ADR-049, thử nghiệm), thông báo chờ máy chủ khởi động (wireframe mục 14) | React + Vite + Tailwind ở `frontend/`, build tĩnh, FastAPI phục vụ ở `/` (`src/main.py`); dev dùng Vite proxy `/api`; MVP chỉ web desktop |
| REST API | Đọc danh sách lead, thẻ chi tiết, danh mục xe, khuyến mại, tồn kho; endpoint chat; hoàn tác | FastAPI. Danh sách endpoint: `docs/api-contract.md`. Cổng đăng nhập Supabase Auth trên `/api` khi có `SUPABASE_URL` (`src/api/auth.py`, ADR-031) |
| Chat agent | Cổng vào (che PII, cú pháp kênh liên lạc, chặn injection — chặn thì 0 token) → vòng ReAct ≤ 6 bước (LLM chọn tool) → tool chạy nghiệp vụ → `respond` → backend soạn khối. Model từ chối sau một lời gọi tool sai tham số thì được thử lại một lần, rồi báo "chưa xử lý được", không báo ngoài phạm vi | ADR-032, ADR-039, ADR-048. Code: `src/agents/chat/service.py`; trạng thái chờ nút ở bảng `chat_actions`, không ở RAM. Mỗi bước (cổng, vòng agent, tool, kiểm, ghi, chấm…) gửi event SSE `step` kèm thời gian, TTFT (ADR-047) |
| Tools | `find_leads` · `create_lead` · `record_note` (tự ghi kênh liên lạc đọc từ `[..]`) · `record_purchase` · `hide_lead` · `restore_lead` · `mark_invalid` · `ask_about_lead` · `search_leads` · `get_inventory` · `get_promotions` · `explain_score` (giải thích điểm bằng lời) · `undo_last` · `respond` | `src/agents/tools/`: vỏ mỏng gọi `src/agents/chat/ops.py` (nghiệp vụ dùng chung với nút bấm, `actions.py`). Tham số tool **phẳng** (`finance` + `finance_quote`…): `gpt-oss-120b` gửi sai schema lồng nhau. Guardrail bằng code: khách nêu trong tin, trích dẫn nguyên văn + từ khoá (`claims.py`), trùng → nút chọn, ghi đè / mua / ẩn / hiện lại / `invalid` → nút xác nhận; không có tool xoá |
| LLM gateway | Vai trò `agent` (tool calling) / `json` (vá tóm tắt, trả lời tra cứu) / `judge` (eval) / `import` (nạp Excel chạy nền: timeout, ngân sách token riêng) — mỗi vai trò một chuỗi provider; timeout, retry, fallback có đánh dấu `degraded`; callback Langfuse | ADR-033, ADR-046. `src/services/llm.py` |
| Đường ống xử lý text | RAW → trích tín hiệu (kèm trích dẫn) → kiểm trích dẫn → cập nhật trường → chấm → `summary_md` (bản vá, `same_as`, ADR-034) | Dùng chung cho chat, ảnh, migrate; nguồn `import` · `chat` · `image` · `spreadsheet` (ADR-036) |
| Nạp Excel | Upload → đọc file, tìm dòng tiêu đề, ghép cột bằng từ điển + TVV xác nhận → xem trước (chưa gọi LLM) → nạp chạy nền, mỗi dòng một transaction (vai LLM `import`), dòng trùng SĐT hỏi gộp → hoàn tác cả lô | ADR-045 (bản thô sơ cho demo). Code: `src/imports/`; bảng `imports`, `import_rows` |
| Đọc ảnh chụp đoạn chat | Code (OpenCV) tách bong bóng, gán TVV / KH → VLM chép chữ từng bong bóng → TVV duyệt → gửi vào chat (`source = image`), đi đường ống chat | ADR-049, thử nghiệm. Code: `src/vision/`. VLM qua API kiểu OpenAI (mặc định llama-server Vintern trên máy), không qua gateway / Langfuse, không lưu ảnh. Bản live không có VLM nên mục "Ảnh" tắt |
| Bộ dựng tín hiệu | Đọc `leads`, `lead_events`, `lead_interested_models` → suy ra đầu vào cho lõi chấm điểm (vd. số lần không nghe liên tiếp kể từ lần nghe gần nhất, trạng thái cọc theo sự kiện cọc mới nhất, số mẫu xe đang quan tâm). Không đọc `summary_md` | Đã có: `src/db/signals.py` |
| Tồn kho | Mỗi mẫu xe: các màu, giá, số lượng còn (ADR-024, ADR-025) | `src/db/inventory.py`; dùng chung cho `GET /inventory` và tool của agent (US-12) |
| Lõi chấm điểm | Barem rule đọc file cấu hình có phiên bản (`config/scoring/<BAREM_VERSION>.yaml`) + LLM chỉnh ±k (k = 5, chưa làm). Code: `src/scoring/` (hàm thuần, không DB, không LLM); câu chữ lý do `src/scoring/reasons.py`; chấm + lưu `src/db/scoring.py` (chỉ thêm dòng `scores` khi điểm đổi) | LLM chỉnh chỉ thấy tín hiệu đã ẩn danh (ADR-006) |
| Script admin | Migrate (US-09, hoãn sau MVP — ADR-027), phát hành barem và chấm lại (US-10), chạy eval | Chạy tay, chưa có giao diện admin |

## Ngân sách gọi LLM (tiết kiệm token)

| Việc | Số lần gọi | Khi nào |
|---|---|---|
| Vòng ReAct (chọn tool, kết thúc bằng `respond`) | 2–4 lần / tin nhắn, trần 6 | đồng bộ, stream status |
| Cập nhật `summary_md` | 1 lần / ghi chú mới | đồng bộ, LLM chỉ trả bản vá (ADR-030, ADR-034) |
| Trả lời câu hỏi về một khách | +1 lần trong tool `ask_about_lead` | đồng bộ |
| LLM chỉnh ±k (chưa làm) | 1 lần (hoặc 3 lần lấy đa số) khi tín hiệu đổi; có cache | ADR-033 |
| Tin bị chặn ở cổng vào (injection, sai cú pháp kênh) · bấm nút xác nhận / chọn khách · câu nhắc | 0 | backend xử lý |
| Độ gấp theo ngày (ADR-019) | 0 — chỉ rule | chấm lại khi phiên chat kết thúc và khi trang mở |
| Danh sách lead, màn chi tiết, Danh mục, tìm trong chat | 0 | đọc DB / làm ở giao diện |

## Công nghệ

| Hạng mục | Chọn | Lý do |
|---|---|---|
| Backend | FastAPI | Có sẵn trong khung; async; Swagger |
| Agent | Vòng ReAct viết bằng LangChain (`bind_tools`, `StructuredTool`) | ADR-032: vòng lặp ngắn, điều kiện dừng nằm trong code; không dùng LangGraph (thư viện còn trong `requirements.txt` từ khung) |
| Frontend | React + Vite + Tailwind, build tĩnh | Deploy riêng trên Vercel (ADR-029); FastAPI vẫn phục vụ được `dist/`. MVP chỉ web desktop |
| Database | Postgres (deploy: Supabase, ADR-029) | Ổ đĩa container miễn phí mất khi redeploy (ADR-005); có full-text search |
| LLM | Qua FPT AI Factory (tương thích OpenAI, có tool calling): `agent`, `json` = `gpt-oss-120b`; `import` = DeepSeek-V4-Flash, dự phòng `gpt-oss-120b`; `judge`: chưa chọn (để sau) | LLM gateway theo vai trò, đổi bằng `.env` (ADR-033, ADR-046) |
| Tracing | Langfuse Cloud (tuỳ chọn, bật khi có key) | ADR-033; chỉ text đã che PII. Score trên trace: `reported_wrong` ("Báo sai"), `turn_status` (lượt kết thúc thế nào: `ok` · `blocked` · `fallback` · `unfinished` · `failed`; xem tỷ lệ lỗi toàn hệ thống, 17/10) |
| Vector store | Không dùng | Non-goal MVP (`docs/spec/scope.md`) |

## Data model

Đã duyệt 2026-10-02 (ADR-023; màu xe: ADR-024, ADR-026; giá theo màu: ADR-025). Postgres;
migration bằng Alembic. Code: model `src/db/models.py` · migration `migrations/versions/` ·
mock `src/db/seed.py` · bộ dựng tín hiệu `src/db/signals.py` · tồn kho `src/db/inventory.py`.
Sơ đồ dưới phải khớp model; đổi bảng thì sửa cả hai.

```mermaid
erDiagram
  leads ||--|| lead_contacts : "PII tách riêng"
  leads ||--o{ raw_entries : "RAW, chỉ thêm"
  leads ||--o{ lead_events : "mốc có ngày"
  leads ||--o{ field_history : "lịch sử trường"
  leads ||--o{ scores : "lịch sử điểm"
  leads ||--o{ lead_interested_models : ""
  car_models ||--o{ lead_interested_models : ""
  car_models ||--o{ promotion_car_models : ""
  car_models ||--o{ car_model_colors : "tồn kho theo màu"
  colors ||--o{ car_model_colors : ""
  promotions ||--o{ promotion_car_models : ""
  raw_entries ||--o{ lead_events : "căn cứ"
  car_models ||--o{ lead_events : "xe lái thử, cọc, mua"
  raw_entries ||--o{ field_history : "căn cứ"
  raw_entries ||--o{ lead_interested_models : "căn cứ"
  chat_sessions ||--o{ chat_messages : ""
  chat_sessions ||--o{ chat_actions : "nút chờ bấm"
  chat_messages ||--o| agent_runs : "audit một lượt"
  chat_messages ||--o{ llm_cache : "lần đọc của tin"
  chat_messages ||--o{ raw_entries : "sinh ra"
  chat_messages ||--o{ field_history : "hoàn tác theo tin nhắn"
  imports ||--o{ raw_entries : "nạp Excel, hoàn tác theo lô"
  imports ||--o{ import_rows : "từng dòng"
  import_rows |o--o| leads : "khách tạo ra"
  leads {
    int id PK
    text display_name "tên gọi, được tới LLM"
    text salutation "anh hoặc chị"
    text province
    text status "active hoặc invalid"
    timestamp hidden_at "ẩn khỏi màn hình"
    text finance "4 giá trị"
    text co_decider "4 giá trị"
    date expected_purchase_date
    date expected_purchase_stated_at
    text summary_md
    int current_score "cache để sắp xếp"
    text current_tier
  }
  lead_contacts {
    int lead_id PK
    text phone "khoá chống trùng"
    text zalo
    text messenger
    text full_name "họ tên đầy đủ, ADR-041"
  }
  raw_entries {
    int id PK
    int lead_id FK
    text source "import, chat, image, spreadsheet"
    text text_original "nguyên văn"
    date occurred_at
    timestamp recorded_at
    int chat_message_id FK
    int import_id FK "lô nạp Excel"
    timestamp undone_at
    bool pending "chờ trích tín hiệu (LLM lỗi)"
    bool summary_pending "chờ vá tóm tắt"
  }
  lead_events {
    int id PK
    int lead_id FK
    text type "lái thử, cọc, huỷ cọc, liên lạc, đã mua"
    text contact_outcome
    int car_model_id FK
    date occurred_at "ngày xảy ra"
    timestamp recorded_at "ngày ghi"
    int raw_entry_id FK
    text quote "trích dẫn"
    timestamp undone_at
  }
  field_history {
    int id PK
    int lead_id FK
    text field_name
    text old_value
    text new_value
    int raw_entry_id FK
    text quote
    int chat_message_id FK
    timestamp changed_at
    timestamp undone_at
  }
  scores {
    int id PK
    int lead_id FK
    int score
    text tier
    text rule_version
    json breakdown "nội bộ"
    int llm_adjustment
    text llm_quote
    text trigger
    timestamp computed_at
  }
  lead_interested_models {
    int id PK "bỏ rồi quan tâm lại thì thêm dòng mới"
    int lead_id FK
    int car_model_id FK
    int raw_entry_id FK
    text quote
    timestamp added_at
    timestamp removed_at "đánh dấu, không xoá"
  }
  car_models {
    int id PK
    text name
    text warranty_text
    text aftersales_text
  }
  promotions {
    int id PK
    text title
    text body_text "text thô"
    date valid_from
    date valid_to
  }
  colors {
    int id PK
    text name "đỏ, trắng…"
    text hex
  }
  car_model_colors {
    int car_model_id FK
    int color_id FK
    int price "giá theo màu (ADR-025)"
    int stock_qty "0 = hết hàng"
  }
  promotion_car_models {
    int promotion_id FK
    int car_model_id FK
  }
  chat_sessions {
    int id PK
    timestamp started_at
    timestamp ended_at
  }
  chat_messages {
    int id PK
    int session_id FK
    text role
    text text
    text client_msg_id "duy nhất theo phiên"
    int reply_to_id FK "reply → tin của tư vấn viên"
    json reply "ChatReply đầy đủ (khối)"
    timestamp created_at
  }
  chat_actions {
    text id PK "action_id"
    int session_id FK
    text kind "confirm, choose"
    json payload
    text status "pending, done, expired"
    timestamp created_at
    timestamp resolved_at
  }
  agent_runs {
    int id PK
    int chat_message_id FK
    int session_id FK
    text input_hash
    text provider "provider:model"
    text prompt_version
    text barem_version
    json tool_calls
    json dropped
    json guardrails
    text status "ok, degraded, failed, blocked"
    text error
    int latency_ms
    int tokens
    text trace_id "Langfuse"
    timestamp reported_at "Báo sai"
    text report_reason
    timestamp created_at
  }
  imports {
    int id PK
    text filename
    text file_sha256 "phát hiện nạp lại cùng file"
    text status "preview, running, done, failed, undone"
    int header_row
    json columns "ghép cột"
    json questions "câu hỏi + câu trả lời"
    text error "lý do khi failed"
    timestamp created_at
    timestamp finished_at
    timestamp undone_at
  }
  import_rows {
    int id PK
    int import_id FK
    int row_no "số dòng trong sheet"
    json cells "giá trị gốc từng ô (PII)"
    text state "ok, duplicate, invalid, done, failed"
    int lead_id FK
    int raw_entry_id FK
    text error
  }
  llm_cache {
    text key PK "hash prompt, model, barem, input đã che"
    text kind "facts hoặc json"
    json value
    int chat_message_id FK
    timestamp created_at
  }
```

| Nhóm | Bảng | Vai trò |
|---|---|---|
| Khách hàng | `leads` | Mỗi khách 1 dòng, luôn mở (ADR-015); `status` active / invalid; `hidden_at` = ẩn (ADR-020). Trường tín hiệu là trạng thái hiện tại suy ra từ RAW (ADR-011). `summary_md` là cột (ADR-005). `current_score` chỉ là bản sao điểm mới nhất để sắp xếp |
| | `lead_contacts` | SĐT, Zalo, Messenger. Code dựng context LLM không bao giờ đọc bảng này; xoá theo yêu cầu khách (future) = xoá dòng này |
| Nguồn sự thật | `raw_entries` | Chỉ thêm; nguyên văn ghi chú / chat / transcript; hoàn tác ghi `undone_at`, không xoá |
| | `lead_events` | Mốc có ngày xảy ra + ngày ghi; trỏ về RAW + `quote` (nút 📎). Thứ tự mốc: ngày xảy ra → ngày ghi → `id`. Ngày ghi là `now()` = lúc bắt đầu transaction, nên các mốc ghi chung một transaction (vd. cọc + rút cọc trong một dòng Excel) trùng ngày ghi — `id` giữ đúng thứ tự ghi |
| | `field_history` | Mỗi lần trường đổi: cũ → mới, trích dẫn, tin nhắn gây ra. Hoàn tác = hoàn lại mọi thay đổi cùng `chat_message_id` |
| | `lead_interested_models` | Khách ↔ mẫu xe, có căn cứ; thôi quan tâm thì ghi `removed_at`, không xoá. Barem chỉ đếm dòng chưa có `removed_at` |
| Điểm | `scores` | Lịch sử điểm + phiên bản barem + breakdown (nội bộ) + phần LLM chỉnh + lý do chấm lại; chỉ lưu khi điểm đổi |
| Danh mục | `car_models` | Mẫu xe: tên. Không có giá — giá theo màu. `warranty_text`, `aftersales_text` giữ trong DB cho future work, chưa hiện ở giao diện hay API nào (PO chốt 2026-10-02) |
| | `colors` | Danh mục màu dùng chung (tên duy nhất, mã hex) |
| | `car_model_colors` | Biến thể bán được = mẫu + màu, có `price` và `stock_qty` riêng (ADR-024, ADR-025). `stock_qty = 0` = hết hàng; không có dòng = mẫu không có màu đó. "Giá từ" = giá thấp nhất. Nguồn của `GET /inventory` và màn hình Danh mục |
| | `promotions`, `promotion_car_models` | Khuyến mại, text thô; khớp với khách theo mẫu xe quan tâm |
| Chat | `chat_sessions`, `chat_messages` | Ghi ngay khi gửi; phiên mới không nạp phiên cũ; `client_msg_id` chống gửi trùng |
| | `chat_actions` | Nút chờ bấm (xác nhận, chọn khách); sống qua khởi động lại server (ADR-032) |
| | `llm_cache` | Lần đọc đầu của một tin nhắn (tín hiệu) và kết quả gọi JSON; khoá = hash(phiên bản prompt, model, barem, input đã che); hoàn tác xoá (ADR-033) |
| Nạp Excel | `imports` | Một lô nạp file (ADR-045): hash file, ghép cột, câu hỏi, trạng thái lô. Không lưu file gốc. Hoàn tác lô = hoàn tác mọi RAW có `import_id` đó |
| | `import_rows` | Một dòng dữ liệu của file. Ghi trong cùng transaction với khách nó tạo ra, nên chạy lại không trùng. `cells` chứa PII, xoá sau 90 ngày cùng script dọn log |
| Audit | `agent_runs` | Mỗi lượt chat một dòng (ADR-039); không lưu nguyên văn input; tự xoá sau 90 ngày |

- **Giá trị cố định** (lưu dạng text, chưa có CHECK constraint; khớp `LeadSignals` trong
  `src/scoring/engine.py`):
  - `leads.finance`: `unknown` · `insufficient` · `enough_with_loan` · `enough_cash`.
  - `leads.co_decider`: `unknown` · `self` · `yes_not_involved` · `yes_involved`; không lưu
    quan hệ hay hôn nhân.
  - `lead_events.type`: `test_drive` · `deposit` · `deposit_cancelled` · `contact` · `purchased`.
  - `lead_events.contact_outcome` (chỉ khi `type = contact`): `answered` · `no_answer` · `rejected`.
  - `raw_entries.source`: `import` (ghi chú) · `chat` · `image` (ảnh) · `spreadsheet` (bảng tính, ADR-045) — ADR-036. RAW
    `spreadsheet` = một dòng Excel dạng "Tiêu đề: giá trị", **không** gồm cột tên và kênh liên lạc (vào `lead_contacts`).
- **Không có bảng riêng, ghi trong `summary_md`:** màu thích / ghét, mức quan trọng của mẫu
  xe và màu (ADR-026).
- **Ràng buộc:** `lead_contacts.phone` duy nhất (chống trùng, phát hiện khách đã ẩn);
  `colors.name` duy nhất. **Index dự kiến, chưa tạo** (thêm khi viết truy vấn tương ứng):
  `leads.current_score`, `lead_events (type, occurred_at)`, full-text search trên
  `raw_entries.text_original` cho truy vấn xuyên khách.
- **Không có trong DB:** barem (`config/scoring/`), ứng viên xu hướng (mức Could),
  vector store, nguyên văn từng lần gọi LLM (xem ở Langfuse khi bật, ADR-033).

## Deploy

ADR-029. URL phải chứa `c4-app-XXX`; đội dùng `c4-app-102`. Deploy thẳng từ máy bằng CLI; Render và Vercel không nối với repo GitHub (push hay CI xanh không tự deploy) — luôn build từ `main` đã pull mới nhất.

| Phần | Nơi | Cấu hình |
|---|---|---|
| Frontend | Vercel project `c4-app-102` → <https://c4-app-102.vercel.app>. Deploy: `cd frontend && npx vercel deploy --prod` | `frontend/vercel.json`: rewrite `/api/*` sang backend. Env Vercel (build): `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY`, `VITE_LOGIN_EMAIL`, `VITE_LOGIN_PASSWORD` (điền sẵn form đăng nhập, ADR-031) |
| Backend + agent | Render web service `c4-app-p102-api` (free, Singapore) → <https://c4-app-p102-api.onrender.com>, chạy từ Docker image `tsun165/c4-app-p102-api:latest` (Docker Hub, public). Deploy: `docker build -t tsun165/c4-app-p102-api:latest .` → `docker push ...` → Render "Manual Deploy → Deploy latest reference" | Env trên dashboard: `DATABASE_URL`, `FPT_API_KEY` (một key cho mọi model FPT; từ 15/10 bỏ `FPT_MODEL_KEYS` — ADR-046), `FPT_MODEL`, `LLM_IMPORT_CHAIN` (vai `import`; ADR-046), `LLM_PROVIDER=fpt`, `APP_ENV=production`, `TZ=Asia/Ho_Chi_Minh` (giá trị Literal phải chữ thường), `SUPABASE_URL` + `SUPABASE_PUBLISHABLE_KEY` (bật cổng đăng nhập, ADR-031), `LANGFUSE_PUBLIC_KEY` + `LANGFUSE_SECRET_KEY` + `LANGFUSE_BASE_URL` (bật trace, ADR-033; 17/10 chưa đặt nên Langfuse không có trace `production` nào). Health check `/health`. `render.yaml` không dùng (Blueprint cần repo git) |
| Database | Supabase Postgres `<project-ref>`, session pooler (IPv4). RLS bật cho mọi bảng, không policy (chặn REST; backend nối bằng role `postgres`) | `SUPABASE_DATABASE_URL` trong `.env` → `python -m src.db.push_remote --check` (chỉ đọc) / `--migrate` (Alembic + bật RLS bảng chưa bật, **giữ dữ liệu** — dùng khi migration chỉ thêm bảng / cột cho phép null) / `--yes` (Alembic + seed, xoá dữ liệu cũ ở đích). Chỉ chạy khi PO ra lệnh. Migrate **trước** khi deploy backend — code mới đọc cột mới |

Local: Postgres chạy bằng `docker compose up -d db` (image qua `mirror.gcr.io`, cổng host 5433
vì máy dev có Postgres native giữ 5432). Render free ngủ khi rảnh — mở trước khi demo; giao diện gọi `/health` (Vercel rewrite) và hiện thông báo chờ khi máy chủ đang dậy (wireframe mục 14).

### Sơ đồ deployment

```mermaid
graph LR
    U["Trình duyệt tư vấn viên"] --> V["Vercel<br/>c4-app-102.vercel.app<br/>React build tĩnh"]
    V -- "rewrite /api/*, /health" --> R["Render (Singapore)<br/>Docker image FastAPI + agent"]
    U -- "đăng nhập" --> SA["Supabase Auth"]
    R -- "kiểm token" --> SA
    R --> PG[("Supabase Postgres<br/>session pooler, RLS")]
    R --> F(["FPT AI Factory<br/>gpt-oss-120b"])
    R -.-> LF(["Langfuse Cloud<br/>(tuỳ chọn)"])
    H["Docker Hub<br/>tsun165/c4-app-p102-api"] -- "Render kéo image" --> R
    DEV["Máy PO: build từ main"] --> H
    DEV -- "vercel deploy" --> V
```

## Bảo mật và guardrail

- Secret chỉ đọc qua `src/config.py` từ `.env`; không commit `.env`.
- Bản live: `/api` cần token Supabase Auth (một tài khoản chung, đã tắt đăng ký công khai); form
  điền sẵn nên chỉ chặn gọi API trực tiếp, chưa đủ cho dữ liệu khách thật (ADR-031). DB: RLS bật
  mọi bảng, không policy → REST của Supabase bị chặn.
- Che SĐT, email, CCCD, địa chỉ, biển số, tài khoản Zalo/Messenger bằng code trước khi
  gửi LLM; tên gọi được đi qua (ADR-017).
- Transcript và ghi chú là dữ liệu, không bao giờ là lệnh (chống prompt injection).
- Output LLM qua Pydantic; trích dẫn phải có thật trong RAW, kiểm bằng code.
- Guardrail 7 lớp và governance (audit `agent_runs`, "Báo sai", `/privacy`, xoá log 90 ngày,
  người chịu trách nhiệm): ADR-039. Red-team: `docs/testing.md` mục 2.1.
