# AutoLead

Chấm điểm lead có giải thích cho tư vấn viên đại lý xe điện (đề VFO2O-02, AI20K Build
Phase Cohort 4, đội P-102). Tư vấn viên xem danh sách khách xếp theo điểm hot / warm /
cold kèm lý do, và dùng chat để thêm, cập nhật, tra cứu khách bằng lời tự nhiên.

- Sản phẩm làm gì, cho ai, phạm vi: [`docs/spec/`](docs/spec/README.md)
- Kiến trúc, data model: [`ARCHITECTURE.md`](ARCHITECTURE.md)
- Bản đồ toàn bộ tài liệu: [`docs/README.md`](docs/README.md)

## Về dự án này

Dự án nhóm 4 người làm trong AI20K Build Phase Cohort 4; [tsun165](https://github.com/tsun165) phụ trách sản phẩm và AI
agent. Repo này là bản công khai một commit, tách từ repo của nhóm: đã bỏ tài liệu nội bộ và tên thành viên.

- Toàn bộ khách hàng, số điện thoại, tồn kho và khuyến mại là **dữ liệu giả**; barem chấm điểm là bản mẫu (v0).
- Trong `docs/`, "PO" là chủ dự án; "người chấm A / B" là hai thành viên gán nhãn; "tài liệu nội bộ" là file không công
  khai; số PR (`PR #…`) thuộc repo của nhóm.

## Hiện trạng

| Phần | Trạng thái |
|---|---|
| Lõi chấm điểm (`src/scoring/`, `src/db/scoring.py`) | Chạy, đọc barem mock v0; điểm lưu vào DB; chấm lại toàn bộ: `python -m src.db.rescore` |
| DB (`src/db/`, `migrations/`) | Postgres + Alembic, có mock seed, bộ dựng tín hiệu, tồn kho |
| API (`src/api/routes.py`) | Endpoint đọc, chat thường + SSE, nút bấm (`actions`), "Báo sai", timeline; lỗi có cấu trúc, rate limit theo tài khoản |
| Chat agent (`src/agents/chat/`, `src/agents/tools/`) | ReAct (ADR-032): LLM chỉ chọn tool, backend làm nghiệp vụ và soạn reply dạng khối. 13 tool (ghi, tạo khách, mua, ẩn / hiện lại / `invalid`, hỏi về khách, lọc, tồn kho, khuyến mại, hoàn tác). Cổng vào chặn sai cú pháp kênh liên lạc và injection (0 token); guardrail 7 lớp (ADR-039); fallback từng điểm hỏng (ADR-040); đọc ghi chú không dấu, ngày của mốc (ADR-048). Mỗi lượt gửi các bước + thời gian, TTFT qua SSE (ADR-047). LLM gateway nhiều provider + Langfuse (ADR-033). LLM theo vai (ADR-046): `gpt-oss-120b` qua FPT, nạp Excel dùng DeepSeek-V4-Flash |
| Nạp Excel (`src/imports/`) | Bản thô sơ cho demo (ADR-045): đọc file, ghép cột, xem trước, nạp chạy nền mỗi dòng một transaction, dòng trùng SĐT hỏi gộp, hoàn tác cả lô |
| Frontend (`frontend/`) | React + Vite + Tailwind. Landing, màn đăng nhập (nút dùng thử bản demo), tour lần đầu (ADR-044), Lead, Danh mục, màn chi tiết khách (overlay + timeline), `/privacy`; chat render khối qua SSE, nút xác nhận / chọn khách, Báo sai, Thử lại, modal nạp Excel, panel "Luồng AI" (ADR-047) |
| Eval (`eval/`) | Runner `python -m eval.run` + golden dataset (`docs/proposals/chat-golden-dataset/`); chiến lược và chỉ số: `docs/testing.md` mục 2 |
| Tóm tắt khách (`summary_md`) | Tự cập nhật sau mỗi ghi chú, hoàn tác được; thẻ chỉ hiện dòng hiện hành, dòng cũ ở timeline, "quay lại như dd/mm" (ADR-030, ADR-034) |
| Bản live | <https://c4-app-102.vercel.app> (Vercel) → Render (Docker image) → Supabase; cần đăng nhập (ADR-029, ADR-031). Cách deploy: `ARCHITECTURE.md` mục Deploy |

## Chạy local

Yêu cầu: Python 3.11+ (CI dùng 3.11), Node 20.19+ hoặc 22.12+ (cho Vite), Docker. Local không cần
đăng nhập: cổng đăng nhập chỉ bật khi đặt `SUPABASE_URL` (backend) và `VITE_SUPABASE_URL` (frontend).

```bash
pip install -r requirements.txt
cp .env.example .env            # điền FPT_API_KEY khi cần gọi LLM
```

Database (Postgres trong Docker, cổng host 5433):

```bash
docker compose up -d db
alembic upgrade head
python -m src.db.seed           # xoá sạch rồi nạp lại dữ liệu mock
```

Backend (Swagger ở <http://localhost:8000/docs>):

```bash
uvicorn src.main:app --reload --port 8000
```

Frontend khi phát triển (<http://localhost:5173>, gọi `/api` qua proxy tới backend :8000):

```bash
npm --prefix frontend install
npm --prefix frontend run dev
```

Hoặc build một lần rồi mở thẳng backend (<http://localhost:8000>), FastAPI phục vụ luôn giao diện:

```bash
npm --prefix frontend run build
```

Kiểm tra trước khi commit (test DB tự skip khi không có Postgres):

```bash
ruff check src/ tests/
pytest tests/
```

## Cấu trúc thư mục

```
src/
  scoring/           Lõi chấm điểm: hàm thuần, không DB, không LLM
  db/                Model SQLAlchemy, session, seed mock, bộ dựng tín hiệu, tồn kho
  imports/           Nạp Excel: đọc file, ghép cột, xem trước, nạp chạy nền (ADR-045)
  api/routes.py      Endpoint FastAPI (contract: docs/api-contract.md)
  agents/chat/       Chat agent: cổng vào, vòng ReAct, nghiệp vụ, nút bấm, xử lý bù (ADR-032)
  agents/tools/      Tool của agent (guardrail trong code)
  models/schemas.py  Pydantic schema của API
  services/          LLM gateway nhiều provider (llm.py), tracing Langfuse (tracing.py)
  config.py          Cấu hình đọc từ .env
  main.py            App entry point
migrations/          Alembic
config/scoring/      Barem chấm điểm có phiên bản (chỉ admin)
frontend/            Giao diện tư vấn viên (wireframe: docs/diagrams/ui-wireframe.md)
tests/               pytest
docs/                Spec, ADR, API contract, wireframe — xem docs/README.md
eval/                Runner, case và kết quả evaluation
presentation/        Slide và video Demo Day
```

## Tech stack

| Lớp | Công nghệ |
|---|---|
| Backend | FastAPI + Uvicorn |
| Agent | LangGraph + LangChain |
| LLM | Test: `gpt-oss-120b` qua FPT AI Factory; sau: GPT-4o (đổi bằng `.env`) |
| Database | Postgres, SQLAlchemy 2, Alembic |
| Frontend | React + Vite + Tailwind |
| Lint / test | ruff + pytest |
| DevOps | Docker + GitHub Actions |

## AI governance

- **Khi AI sai, ai chịu trách nhiệm:** MVP là bản demo trên dữ liệu mock; đội Softmax (P-102) chịu trách nhiệm
  chung cho mọi loại lỗi của agent — ghi sai thông tin khách, ghi nhầm khách, lộ PII, trả lời bịa, vượt chi phí.
  Khi triển khai thật, bên vận hành (đại lý / hãng) là bên chịu trách nhiệm dữ liệu khách (ADR-039).
- **Phát hiện:** audit `agent_runs` mỗi lượt chat (model, tool call, guardrail đã kích hoạt) · nút
  "Báo sai" trên mỗi reply · trace Langfuse (tuỳ chọn, chỉ text đã che PII).
- **Đường lên:** agent không chắc → hỏi lại tư vấn viên · tư vấn viên thấy sai → Hoàn tác / "Báo
  sai" → chủ dự án rà, lượt bị báo thành case eval.
- **Sự cố:** tắt tính năng bằng flag → đánh giá phạm vi → sửa → viết RCA.
- **Dữ liệu:** PII che trước khi gửi LLM; log agent giữ 90 ngày; chi tiết ở trang `/privacy`.
- Guardrail 7 lớp: ADR-039.

## License

[MIT](LICENSE) — dùng tự do cho mục đích giáo dục.
