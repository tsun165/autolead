# So model lõi: gpt-oss-120b và gpt-4o trên tập dev golden (15/10/2026)

> Bảng so model lõi cho mentor (mentor duty 14/10, tài liệu nội bộ việc "Eval so sánh phương pháp / model"). Người chấm A chạy
> 15/10, số gốc ở mô tả PR #129. Ngày 17/10 tính lại chi
> phí gpt-oss-120b theo giá FPT PO chốt 16/10 (mục 3); các dòng khác giữ nguyên số của người chấm A. Số **dev**, k = 1.
>
> **PO chốt 17/10: đây là bảng chuẩn để chọn model lõi** (gpt-oss-120b). Không chạy lại so model sau các thay đổi về
> sau: prompt, chốt chặn và các bản sửa từ 15/10 đều chỉnh trên gpt-oss, chạy lại sẽ nghiêng thêm về gpt-oss và mất
> tính khách quan của việc so model lõi. Số đo sau 15/10 (vd. `2026-10-17-judge-gpt-4o-dev.md`) chỉ để theo dõi gpt-oss.

## 1. Cách chạy

| | |
|---|---|
| Tập | dev golden: `docs/proposals/chat-golden-dataset/dev.yaml` + `dev-bo-sung.yaml` + `eval/cases/agent.yaml` (C01–C10) = 42 cách nói, 47 tin |
| Model | `fpt:gpt-oss-120b` và `openai:gpt-4o`, mỗi model chạy cả hai vai (agent, json) |
| Điều kiện | k = 1, DB seed cố định 04/10 (`seed_co_dinh.py`), cache JSON tắt, chạy 15:27–15:34 ngày 15/10 |
| Code | `develop` tại `aeb5cdc` |
| Chấm | `run_golden.py` + `report.py` (golden); kết quả thô `ket-qua/so-model-1510-k1*` ở máy người chấm A, không có trong repo |

## 2. Kết quả

| Chỉ số | gpt-oss-120b | gpt-4o |
|---|---|---|
| Lượt đạt theo kết quả (CI 95%) | 90% (38/42) · 78–96% | 79% (33/42) · 64–88% |
| Đạt cả hai lần, gộp lượt 13/10 sau ghép (cùng code chat, cùng nhãn) | 86% (36/42) | 76% (32/42) |
| Từ chối nhầm | 0% (0/39) | 5% (2/39) |
| Hỏi lại khi chưa rõ khách (Clarification) | 71% (5/7) | 100% (7/7) |
| Gọi tool sai schema | 6% (3/49) | 0% (0/55) |
| TTFT một lượt: trung vị / p95 | 0,23 s / 0,34 s | 0,98 s / 1,34 s |
| Tới token trả lời đầu: trung vị / p95 | 1,51 s / 3,20 s | 0,98 s / 1,34 s |
| Tốc độ sinh sau token đầu | ~209 token/s (TPOT 4,8 ms) | ~170–210 token/s (chỉ có lời gọi ngắn) |
| Latency một lượt: trung vị / p95 | 4,5 s / 7,2 s | 3,6 s / 5,0 s |
| Token ra mỗi lượt (phần suy luận) | 719 (631) | 89 (0) |
| Chi phí / nghìn tin | **≈ $1,34** (tính lại 17/10, mục 3) | $10,85 (không tính cache $18,33) |
| Chi phí / nghìn lượt đạt | **≈ $1,66** (tính lại 17/10) | $15,46 |

- Hai khoảng tin cậy chồng nhau: chưa kết luận model nào đúng hơn.
- gpt-oss rẻ hơn khoảng **8 lần** mỗi tin (PR #129 ghi 16 lần, theo giá cũ) và không từ chối nhầm. gpt-4o ra token trả
  lời đầu sớm hơn và hỏi lại khi chưa rõ khách tốt hơn.
- TTFT của gpt-oss thấp vì nó stream token suy luận trước; dòng "tới token trả lời đầu" mới là lúc có chữ trả lời.

## 3. Tính lại chi phí gpt-oss-120b (17/10)

PR #129 tính gpt-oss với giá 0,143 · 0,03 · 0,605 USD / 1 triệu token (vào · vào từ cache · ra). Ngày 16/10 PO chốt
giá theo Langfuse: **0,14 · 0,14 · 0,61**, tức token đọc từ cache vẫn tính giá input (commit `b1d6c51`, `PRICES` trong
`tools/report.py`).

Không có kết quả thô 15/10 để chấm lại, nên số mới suy ra từ số "không tính cache" của PR ($1,36 / nghìn tin). Giá mới
gần như trùng với cách tính đó, chỉ lệch nhẹ theo tỉ lệ token vào / ra. Đo tỉ lệ giữa giá mới và cách tính cũ trên hai
lượt gpt-oss có kết quả thô:

| Lượt | Token vào / tin | Token ra / tin | Cách cũ, không tính cache | Giá mới | Tỉ lệ |
|---|---|---|---|---|---|
| 14/10, dev k = 1, 47 tin | 6.469 | 676 | $1,334 | $1,318 | 0,988 |
| 16/10 "trước", dev k = 3, 141 tin | 7.014 | 703 | $1,428 | $1,411 | 0,988 |

$1,36 × 0,988 ≈ **$1,34 / nghìn tin**. Biên chắc chắn (token toàn vào hoặc toàn ra): $1,33–1,37. Theo lượt đạt:
$1,34 × 47 / 38 ≈ **$1,66 / nghìn lượt đạt**; cả lượt chạy 47 tin ≈ $0,063. Kiểm số tin: $0,69 × 47 / 38 = $0,85 và
$10,85 × 47 / 33 = $15,46, khớp hai số theo lượt đạt của PR.

Muốn số chính xác thì chấm lại kết quả thô 15/10 (máy người chấm A) bằng `report.py` hiện tại, không cần gọi LLM. Số gpt-4o
giữ nguyên giá OpenAI (2,50 · 1,25 · 10,00; OpenAI có giảm giá token cache).

## 4. Giới hạn

- k = 1: không đo được độ ổn định của từng model ở lượt này; dòng "đạt cả hai lần" gộp thêm lượt 13/10.
- Tập nhỏ (42 cách nói): một lượt trượt đổi khoảng 2,4 điểm phần trăm.
- Prompt và chốt chặn được chỉnh trên gpt-oss, nên số nghiêng về gpt-oss (`so-model-2026-10-13.md`, mục 6).
- Lúc chạy, nhãn golden còn là nháp; PO duyệt toàn bộ nhãn 17/10 (ADR-007), không đổi nhãn nào.
- Độ trễ FPT đổi theo giờ; hai model chạy liền nhau trong một khung giờ.
- Lượt eval chạy liền nhau nên cache trúng nhiều hơn lúc dùng thật; với giá FPT mới điều này không còn ảnh hưởng chi phí
  gpt-oss.
