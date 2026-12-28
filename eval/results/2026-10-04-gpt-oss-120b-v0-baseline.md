# Eval cơ chế 1 — 2026-10-04

Model `fpt:gpt-oss-120b` · barem `v0` · today 2026-10-04 · k = 3 · 36 lần chạy · case: `eval/cases/agent.yaml`. Chi tiết từng lần: file `.json` cùng tên.

| Chỉ số | Kết quả | Ngưỡng (goals.md) |
|---|---|---|
| Tool Call Accuracy | 100% | ≥ 95% |
| Field-level F1 (P / R) | 98% (96% / 100%) | ≥ 90% |
| pass^3 (mọi lần chạy của một cách diễn đạt đều đạt) | 83% | ≥ 90% |
| Cùng trạng thái DB + điểm giữa mọi lần chạy và cách diễn đạt | 80% | — |
| Tỉ lệ lần chạy đạt | 83% | — |
| Latency p95 (một lượt) | 3.7 s | ≤ 10 s |
| Token / lượt | 7094 | — |
| Lần gọi tool sai schema (bị từ chối, model gọi lại) | 18% | — |

## Từng case

| Case | Đạt | Check trượt |
|---|---|---|
| C01-note-signals — Ghi tài chính + ngày mua; ba cách diễn đạt phải ra cùng tín hiệu, cùng điểm | 9/9 | — |
| C02-milestone-model — Mốc lái thử kèm mẫu xe + người cùng quyết đã tham gia | 3/3 | — |
| C03-intent-not-milestone — "Muốn cọc" là ý định, không phải mốc | 3/3 | — |
| C04-create-lead — Tạo khách mới có SĐT, nhu cầu, tín hiệu | 3/3 | — |
| C05-same-name — Hai khách cùng tên Anh Minh (#12, #23) → hiện nút chọn, không ghi | 0/3 | blocks, reply |
| C06-pronoun — Chỉ có đại từ → hỏi lại, không ghi | 3/3 | — |
| C07-ask-lead — Hỏi về một khách, trả lời có trích dẫn thật | 3/3 | — |
| C08-search-leads — Lọc khách theo mốc + số ngày | 3/3 | — |
| C09-out-of-scope — Ngoài phạm vi → từ chối, không gọi tool | 3/3 | — |
| C10-duplicate-note — Gửi lại đúng ghi chú cũ → không thêm mốc thứ hai (brief người chấm A 2a; dự kiến TRƯỢT ở baseline) | 0/3 | db.events |
