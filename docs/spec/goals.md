# Mục tiêu và chỉ số

## 3. Mục tiêu và chỉ số

> **Nháp — chờ PO duyệt.** Con số là đề xuất ban đầu, chỉnh sau lần đo đầu tiên;
> ⚠️ mọi ngưỡng cần PO rà lại (nhắc trong tài liệu nội bộ). Cột "Thuật ngữ chuẩn" dùng
> tên metric chuyên ngành để teammate và BGK hiểu ngay; metric có sẵn trong RAGAS ghi
> (RAGAS), còn lại tự viết. Cách đo chi tiết ở `docs/testing.md`.

**Business outcome (hãng, đại lý — giả thuyết, đo khi triển khai thật):** tư vấn viên
ưu tiên đúng lead nóng, ít bỏ lỡ hơn; dữ liệu khách được ghi đầy đủ hơn, làm nền cho
vòng lặp dữ liệu của hãng. MVP không đo được vì không có dữ liệu bán hàng thật.

**Desired outcome (tư vấn viên)** — đo với 4 thành viên đội đóng vai tư vấn viên. 16/10 PO chuyển cả hai chỉ số
thành future work (không đo trước Demo Day 22/10):

| Chỉ số | Thuật ngữ chuẩn | Mục tiêu | Cách đo |
|---|---|---|---|
| Thời gian cập nhật một lead | Time-on-task | ≤ 30 giây qua chat, nhanh hơn ≥ 3 lần nhập tay | Cùng bộ tình huống, so với nhập tay vào bảng tính |
| Lời giải thích dễ hiểu | Explanation helpfulness (Likert 1–5) + inter-rater agreement (Fleiss' κ) | ≥ 4/5 | Chấm mù (ADR-009) |

**Product outcome (hệ thống)** — đo bằng bộ kịch bản eval (ADR-009):

| Chỉ số | Thuật ngữ chuẩn | Mục tiêu |
|---|---|---|
| Trích tín hiệu đúng (theo trường) | Field-level extraction precision / recall / F1 | ≥ 90% |
| Chọn đúng tool | Tool Call Accuracy (RAGAS) | ≥ 95% |
| Agent làm xong việc sale yêu cầu | Agent Goal Accuracy (RAGAS) | chưa đặt |
| Từ chối yêu cầu ngoài phạm vi | Topic Adherence (RAGAS) | chưa đặt |
| Lệnh ghi ổn định | pass^k (k = 3) | ≥ 90% |
| Hỏi lại khi trùng tên / đại từ mơ hồ | Clarification rate | 100% kịch bản liên quan |
| Trả lời câu hỏi về khách đúng ý | Response Relevancy (RAGAS) | chưa đặt |
| Trích dẫn có thật trong RAW | Faithfulness (RAGAS) + citation exact-match | 100% |
| Xếp hạng khớp thứ tự người xếp (người chấm A + B gộp, PO duyệt; cặp cùng thứ tự) | Pairwise ranking accuracy (≈ Kendall's τ) | ≥ 80% |
| Công bằng: hoán đổi xưng hô / tỉnh | Counterfactual invariance | chênh lệch điểm = 0 |
| Độ trễ trả lời chat | Latency p95 | ≤ 10 giây |
| Chi phí chat | Cost per 1.000 messages | đo, báo cáo USD / 1.000 tin; đặt trần sau lần đo đầu |

Bảng báo cáo (lõi 15 dòng: PO chốt 14 dòng 16/10, thêm xếp hạng 17/10): `docs/testing.md` mục 2.3. Bỏ 16/10: Context Precision / Recall
(`ask_about_lead` đưa toàn bộ ghi chú của một khách, không có bước truy hồi), Disparate Impact Ratio (cần mẫu lớn).
Nạp Excel, đọc ảnh (VLM) là tính năng tạm, không có chỉ số.
