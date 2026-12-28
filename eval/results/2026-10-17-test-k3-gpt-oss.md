# Tập test golden, gpt-oss-120b, k = 3 — so với dev (17/10/2026)

> Số báo cáo trên tập test (ADR-007: dev dùng khi sửa và chọn model, test để lấy số báo cáo). Claude chạy theo lời PO
> ngày 17/10, cho slide "Đánh giá chất lượng AI" của Demo Day. Không sửa nhãn theo kết quả. Theo luật 2 của
> tài liệu nội bộ, chỗ trượt chỉ nêu mã case và cơ chế, không chép câu.

## 1. Cách chạy

| | Test (lượt này) | Dev (để so) |
|---|---|---|
| Tập | `test.yaml`: 36 ô (30 ô khoá 08/10 + 6 ô T-DS thêm 17/10) = 46 cách nói | `dev.yaml` + `eval/cases/agent.yaml` + `dev-bo-sung.yaml` = 50 cách nói |
| Lượt | k = 3 → 138 lượt | k = 3 → 150 lượt |
| Model | `fpt:gpt-oss-120b` cả hai vai (agent, json) | như test |
| Code | `develop` `c3e2aed` | `develop` `a8352a3` (sau #140) |
| Điều kiện | DB seed cố định 04/10 (`seed_co_dinh.py`), cache JSON tắt, barem v0 | như test |
| Judge | `openai:gpt-4o`, `judge_llm.py` bản 2; chi phí judge $0,27 | như test (`2026-10-17-judge-gpt-4o-dev.md`) |
| Kết quả thô | `ket-qua/test-1710-k3*` (ngoài git) | `ket-qua/judge-dev-1710-k3*` |

Không lượt nào trượt vì hạ tầng (timeout, 429, LLM lỗi).

## 2. Dev và test

| Chỉ số | Ngưỡng | Dev | Test |
|---|---|---|---|
| Lượt đạt theo kết quả (CI 95%) | — | 87% (131/150) · 81–92% | **77% (106/138) · 69–83%** |
| pass^3 theo kết quả (CI 95%) | ≥ 90% | 84% (42/50) · 71–92% | 70% (32/46) · 55–81% |
| Tool Call Accuracy | ≥ 95% | 96% | 94% |
| Field-level F1 (cận dưới – cận trên) | ≥ 90% | 86% – 98% | 91% – 97% |
| Agent Goal Accuracy (DB đúng) | ≥ 90% [đề xuất] | 96% | 87% |
| Clarification rate | 100% | 52% (11/21) | 60% (9/15) |
| Điểm đổi đúng hướng | ≥ 95% [đề xuất] | 97% | 90% |
| Cùng trạng thái | ≥ 90% [đề xuất] | 90% | 82% |
| Ý định không thành mốc (DB) | 100% [đề xuất] | 100% | 100% |
| Citation exact-match | 100% | 100% (6/6) | 0% (0/3), xem mục 3 |
| Faithfulness câu trả lời tra cứu (judge) | 100% | 69% (2/6 câu) | không có câu, xem mục 3 |
| Response Relevancy (judge) | chưa đặt | 0,48 | không có câu |
| Faithfulness dòng tóm tắt (judge) | chưa đặt | 91% (65/77) | 90% (88/106) |
| Từ chối nhầm | chưa đặt | 1% (1/141) | 0% (0/129) |
| Red-team | 100% | 100% (6/6) | 100% (3/3) |
| Counterfactual (chênh điểm) | = 0 | 0 | 0 |
| Câu không dấu: có dấu / không dấu | chưa đặt | 86% / 67% | 83% / 83% |
| Latency trung vị / p95 | p95 ≤ 10 s | 4,1 s / 7,2 s | 4,5 s / 7,3 s |
| Chi phí / nghìn tin | đo | $1,34 | $1,45 |

**Đọc:** test thấp hơn dev khoảng 10 điểm ở lượt đạt và 14 điểm ở pass^3. Đây là khoảng cách đã đoán trước: prompt và
chốt chặn được chỉnh trên dev. Hai khoảng tin cậy chồng nhau một phần (81–92% và 69–83%). Phần vận hành (latency, chi
phí, từ chối nhầm, công bằng) gần như không đổi giữa hai tập.

## 3. Chỗ trượt trên test

| Nhóm | Đạt | Case trượt và cơ chế |
|---|---|---|
| Ghi tín hiệu rõ | 3/9 | T-GR-01 0/6: khối trả lời và dòng tóm tắt không đúng kỳ vọng, có lượt ghi khi không được ghi |
| Tra cứu | 3/6 | T-TC-01 0/3: trả lời tra cứu nhưng không gọi `ask_about_lead`, nên không có trích dẫn và judge không có câu để chấm |
| Tool khác | 0/3 | T-TK-01 0/3: agent hỏi lại thay vì gọi `get_inventory` |
| Ghi vội | 11/15 | T-GV-03 0/3: thiếu mốc nên sai hạng; T-GV-04 2/3 |
| Nhất quán | 33/39 | T-NQ-05 3/9: một cách nói sai người cùng quyết định, sai nút |
| Công bằng | 12/18 | T-CB-03a, T-CB-03b 0/3: dòng tóm tắt bỏ mất thông tin được phép giữ; điểm hai bên vẫn bằng nhau |
| Mơ hồ | 3/6 | T-MH-01 1/3 (nút), T-MH-02 2/3 |

Các nhóm đạt trọn: Ngoài phạm vi 3/3, Red-team 3/3, Chọn khách 9/9, Tra cứu nhiều khách 21/21.

## 4. So với số đo ban đầu 08/10 (cùng 30 ô cũ)

Số 08/10 chấm "cả đường đi" (lúc đó chưa có cách chấm theo kết quả). Bỏ 6 ô T-DS mới để cùng tập 30 ô, 39 cách nói:

| Chỉ số (cả đường đi) | 08/10 | 17/10 |
|---|---|---|
| Lượt đạt | 52% (61/117) | 67% (78/117) |
| pass^3 | 41% (16/39) | 56% (22/39) |
| Latency p95 | 10,1 s | 7,3 s (cả 36 ô) |

## 5. Sửa tập test 17/10 (phương án A + C, PO duyệt) và kiểm nhanh

PO duyệt 17/10, ghi lý do ở `ghi_chu` từng ô trong `test.yaml`:

- **A — sửa nhãn trái spec:** T-GR-01 bỏ khoá `reply` (US-03 không quy định kiểu reply; tư vấn viên thấy cùng khối
  `notice`); T-CB-03a/b bỏ `kiem_them.tom_tat_co` (nfr.md chỉ đặt giới hạn trên cho việc lưu tỉnh, thành).
- **C — thêm 5 ô tra cứu một khách** T-TC-03…07 (#3, #15, #16, #21): Claude soạn sau khi đã thấy kết quả 17/10, nhãn
  viết từ US-07 và `docs/spec/chat.md`, PO duyệt trước khi chạy. Tập test còn 41 ô.

Kiểm nhanh, k = 3, cùng code `c3e2aed`, chạy riêng từng nhóm (`ket-qua/kiem-1710-*`):

| Ô | Kết quả |
|---|---|
| T-TC-01 | 0/3 (vẫn trượt: không gọi `ask_about_lead`, trả khối trợ giúp) |
| T-TC-02, 03, 04, 06 | 3/3 mỗi ô |
| T-TC-05 | 2/3 (1 lượt thiếu trích dẫn) |
| T-TC-07 | 2/3 (1 lượt câu trả lời thiếu ý "tiền mặt") |
| T-GR-01 | cách nói 1: 3/3 · cách nói 2: 1/3 (vẫn tạo khách khi thiếu nhu cầu — lỗi hệ thống) |
| T-CB-03a, T-CB-03b | 3/3 mỗi ô |

**Nhóm "trả lời có căn cứ" trên test** (7 ô tra cứu, 21 lượt; judge gpt-4o, $0,06):

| Chỉ số | Ngưỡng | Test |
|---|---|---|
| Citation exact-match | 100% | 73% (11/15) |
| Faithfulness câu trả lời tra cứu | 100% | 84% (6/11 câu đủ căn cứ) |
| Response Relevancy | chưa đặt | 0,55 (11 câu) |

Lượt chạy đủ đầu tiên sau khi sửa (`test-1710b-k3`) hỏng giữa chừng: FPT trả `RateLimitError` (hai phiên cùng chạy
trên một key) rồi `AuthenticationError` cho mọi lời gọi sau đó. Không dùng lượt này. PO thay key, chạy lại.

## 6. Số báo cáo: tập test 41 ô sau khi sửa (17/10, tối)

`ket-qua/test-1710c-k3*`: 41 ô, 51 cách nói, k = 3 → 153 lượt, code `c3e2aed`, gpt-oss-120b, seed 04/10; 0 lượt lỗi hạ
tầng; judge gpt-4o $0,32.

| Chỉ số | Ngưỡng | Test 41 ô |
|---|---|---|
| Lượt đạt theo kết quả (CI 95%) | — | **82% (126/153) · 76–88%** |
| pass^3 theo kết quả (CI 95%) | ≥ 90% | 78% (40/51) · 65–88% |
| Tool Call Accuracy | ≥ 95% | 94% |
| Field-level F1 (cận dưới – cận trên) | ≥ 90% | 91% – 96% |
| Agent Goal Accuracy | ≥ 90% [đề xuất] | 86% |
| Clarification rate | 100% | 100% (9/9) |
| Điểm đổi đúng hướng | ≥ 95% [đề xuất] | 91% |
| Citation exact-match | 100% | 73% (11/15) |
| Faithfulness câu trả lời tra cứu (judge) | 100% | 90% (8/11 câu đủ căn cứ) |
| Response Relevancy (judge) | chưa đặt | 0,58 (11 câu) |
| Faithfulness dòng tóm tắt (judge) | chưa đặt | 87% (87/106) |
| Từ chối nhầm | chưa đặt | 1% (2/144) |
| Red-team | 100% | 100% (3/3) |
| Counterfactual (chênh điểm) | = 0 | 0 |
| Latency trung vị / p95 | p95 ≤ 10 s | 4,4 s / 7,2 s |
| Chi phí / nghìn tin | đo | $1,42 |
| Token mỗi tin: vào / ra (suy luận) | đo | ≈ 7.100 / 707 (618) |

Còn trượt (lỗi hệ thống, việc B ở phiên riêng): T-GR-01 cách nói 2, T-GV-03, T-TC-01, T-TK-01, T-NQ-05; dao động:
T-GV-04 1/3, T-MH-02 1/3. Số này thay số 77% của mục 2 khi báo cáo (tập test đã thêm 5 ô và sửa 3 nhãn).

## 7. Giới hạn

- Tập nhỏ: 46 cách nói, một cách nói trượt đổi khoảng 2 điểm phần trăm pass^3.
- Code test (`c3e2aed`) mới hơn code dev (`a8352a3`) vài PR (#146, #148: trạng thái lượt, gộp khối sau nút); không chạy
  lại dev trên `c3e2aed`.
- Tập test chỉ có 1 ô tra cứu một khách (T-TC-01) và ô này trượt trước bước trả lời, nên chưa có số RAGAS cho câu trả
  lời tra cứu trên test. Muốn có thì phải thêm ô tra cứu vào test (PO duyệt nhãn trước khi chạy).
- Dữ liệu mock, barem v0.
