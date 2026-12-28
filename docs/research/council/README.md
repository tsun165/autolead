# Hội đồng AI viết ghi chú, transcript (ADR-027 bước 3)

| File | Nội dung |
|---|---|
| `prompt.md` | Prompt chung cho ChatGPT, Gemini, Claude — dán làm tin nhắn đầu |
| `batch-1.json` → `batch-4.json` | Khung lead chia 4 lô × 10 khách (từ `src/db/mock/leads_skeleton.json`, bỏ điểm, giữ hạng) |
| `<ai>-batch-<n>.json` | Kết quả từng AI từng lô (PO lưu vào) — 12 file |

Bước 4 (Claude, 2026-10-02): `python -m src.db.mock.merge_council` → `src/db/mock/leads.json`.
Mỗi lead lấy bản một AI làm gốc (luân phiên cho đa dạng, ưu tiên bản ít lỗi), kiểm từng câu
khớp giá trị của khung. Kết quả: gốc Claude 25 · Gemini 9 · ChatGPT 6 lead.

Ghi nhận khi kiểm 12 file: `chatgpt-batch-4.json` thực ra là lô 3 (thiếu lô 4 của ChatGPT) ·
`gemini-batch-1.json` cụt, chỉ 2/10 lead · ChatGPT gắn `{d:N}` vào ghi chú (đã tự gỡ), câu
máy móc, đổi sai thời gian dự kiến mua · Claude văn phong tự nhiên, thời gian khớp nhất.
