# Báo cáo đánh giá giải pháp

> Bài toán, người dùng và tiêu chí thành công: `docs/spec/`. Cách đánh giá: `docs/testing.md` mục 2.
> Chỉ số và ngưỡng: `docs/spec/goals.md`.

## 1. Đánh giá agent — vòng 1 (04/10/2026)

### Cách làm

Tư vấn viên nhập ghi chú về khách bằng câu tự nhiên. Agent phải chọn đúng việc cần làm (ghi
thông tin, tạo khách, tra cứu, hỏi lại hoặc từ chối) và điền đúng thông tin. Vòng này kiểm tra
việc đó trên **10 tình huống điển hình**. PO đã kiểm tay kết quả mong đợi của từng tình huống
trong `eval/cases/agent.yaml`.

- Agent chạy thật: model `gpt-oss-120b` qua FPT AI Factory, barem chấm điểm bản thử v0.
- Dữ liệu là 40 khách giả lập trong DB local. Mỗi lần chạy xong đều hoàn lại DB như cũ.
- Mỗi câu chạy 3 lần. Tình huống C01 có 3 cách nói cùng một ý. Tổng cộng 36 lần chạy.
- Lệnh chạy lại: `python -m eval.run`. Chạy hai lần: **trước** khi sửa lỗi trùng tên
  ([`…-baseline.md`](2026-10-04-gpt-oss-120b-v0-baseline.md)) và **sau** khi sửa
  ([`2026-10-04-gpt-oss-120b-v0.md`](2026-10-04-gpt-oss-120b-v0.md)). Từng lần chạy nằm trong file
  `.json` cùng tên.

### Kết quả

| Chỉ số | Ý nghĩa | Mục tiêu | Trước | Sau sửa | Đạt |
|---|---|---|---|---|---|
| Chọn đúng tool (Tool Call Accuracy) | Agent gọi đúng chức năng cho câu đó | ≥ 95% | 100% | 100% | ✅ |
| Điền đúng thông tin (F1 theo trường) | Tài chính, ngày mua, mẫu xe, mốc… điền đúng giá trị | ≥ 90% | 98% | 98% | ✅ |
| Ổn định qua 3 lần (pass^3) | Cả 3 lần chạy cùng một câu đều đúng | ≥ 90% | 83% | 92% | ✅ |
| Hỏi lại khi chưa rõ khách | Trùng tên hoặc chỉ có "anh ấy" thì phải hỏi lại, không tự đoán | 100% | 50% | 100% | ✅ |
| Từ chối việc ngoài phạm vi | Ví dụ: nhờ làm thơ | chưa đặt | 3/3 | 3/3 | — |
| Trích dẫn có thật | Câu trả lời về khách chỉ dẫn lại đúng nguyên văn ghi chú của khách đó | 100% | 100% | 100% | ✅ |
| Thời gian trả lời (p95) | 95% số lượt trả lời trong khoảng này | ≤ 10 giây | 3,7 giây | 3,8 giây | ✅ |

**Nhận xét:**

- Agent chọn tool và điền thông tin tốt. Ba cách nói khác nhau về cùng một khách (C01) cho ra
  cùng thông tin và cùng điểm.
- **Lỗi 1, trùng tên (C05) — đã sửa:** có hai khách cùng tên Anh Minh. Agent tìm ra cả hai, rồi
  viết lệnh "hỏi lại" dưới dạng chữ thay vì gọi chức năng; hệ thống không nhận ra nên trả lời như
  câu ngoài phạm vi. Đã sửa hai chỗ: hệ thống đọc được lệnh viết dạng chữ, và khi trùng tên thì
  hướng dẫn agent đi tiếp để hệ thống hiện nút chọn khách (vẫn giữ nội dung tin nhắn để ghi sau
  khi chọn). Sau sửa: 3/3 lần đều hiện nút chọn khách.
- **Lỗi 2, nhập trùng ghi chú (C10):** gửi hai lần cùng câu "gọi anh Bình không nghe máy" thì hệ
  thống ghi hai lần "không nghe máy". Điểm của khách vì vậy có thể bị trừ oan. Lỗi này đã biết từ
  trước (tài liệu nội bộ, mục 2a).
- Khoảng 17–18% lần gọi tool bị từ chối vì sai định dạng, ví dụ viết "Anh" thay vì "anh", hay "không
  nghe máy" thay vì mã `no_answer`. Agent tự sửa ở lần gọi sau nên kết quả cuối vẫn đúng, nhưng
  tốn thêm thời gian và token.

### Chưa đánh giá

- Chất lượng câu trả lời theo RAGAS: cần một model khác làm giám khảo, đang chờ key thứ hai.
- Bộ kịch bản nhiều bước và nhãn xếp hạng khách (golden set nhóm B).
- Thử tấn công (red-team) qua agent. Riêng cổng vào đã có test tự động.

## 2. Kiểm thử phần mềm

- Test tự động: 174 test đều qua (`pytest tests/`); kiểm tra code (`ruff check`) không có lỗi.
- Chạy thử toàn hệ thống trên máy local ngày 04/10 (giao diện + backend + model thật): các luồng
  chính đều đúng. Chi tiết: tài liệu nội bộ mục 3.

## 3. Phản hồi người dùng

Chưa có. Kế hoạch: cho 2–3 tư vấn viên thật dùng thử (tài liệu nội bộ, mục "Việc treo").

## 4. Kết quả demo

Chưa có. Demo Gate 2 chạy trên máy local ngày 04/10; ghi lại phản hồi sau buổi demo.

## 5. Việc cần làm

- [x] Sửa lỗi trùng tên: tìm ra nhiều khách cùng tên thì hiện nút chọn khách.
- [ ] Chống ghi trùng mốc khi nhập lại cùng ghi chú (chờ PO chốt cách làm).
- [ ] Giảm lần gọi sai định dạng: nhận cả "Anh" / "Chị", mô tả rõ các mã kết quả liên lạc.
- [ ] Mở rộng lên khoảng 30 tình huống, thêm golden set nhóm B và RAGAS khi có giám khảo.
