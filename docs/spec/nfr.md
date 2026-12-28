# Yêu cầu phi chức năng

## 7. Yêu cầu phi chức năng

- **Giải thích được:** mỗi điểm kèm lý do theo 4 trục, trích căn cứ (nguồn, ngày).
  Tư vấn viên thấy lý do, không thấy trọng số, điểm thành phần hay phiên bản barem
  (bí mật của hãng, ADR-008). Breakdown đầy đủ chỉ dùng nội bộ (hãng, eval).
- **Truy vết nguồn:** mọi tín hiệu và mọi dòng `summary_md` trỏ về RAW gốc (ghi chú,
  lời kể, transcript; future: ảnh gốc) — để biết sai do AI hay do dữ liệu đầu vào đã
  sai.
- **Thiếu khác xấu:** mỗi trường tín hiệu có giá trị "chưa rõ"; thiếu thông tin
  không bị coi là tín hiệu xấu.
- **Không trừ điểm vì nằm im:** chỉ phản hồi của khách (không nghe máy, từ chối…)
  mới đổi điểm; việc tư vấn viên chưa liên lạc không phải tín hiệu về khách. Độ mới
  của thông tin hiện ở cột "Liên lạc gần nhất" (ADR-010), không kéo điểm xuống.
- **Thời điểm mua (ADR-018, ADR-019):** tư vấn viên chịu trách nhiệm về thời điểm
  khách nêu. Cụm rõ được quy đổi sang ngày tuyệt đối (ngày dự kiến mua) kèm ngày ghi;
  cụm mơ hồ không quy đổi, chỉ vào `summary_md`. Barem tính độ gấp bằng ngày dự kiến
  so với hôm nay (không gọi LLM), nên điểm có thể đổi theo ngày khi tới gần hoặc quá
  ngày dự kiến — đây là ngày khách nêu, không phải phạt vì nằm im. Quá ngày dự kiến
  thì không còn cộng điểm độ gấp, lý do nhắc tư vấn viên hỏi lại.
- **Tối thiểu hoá PII (ADR-017):** tên gọi của khách (vd. "Minh", "Lan") được đi qua
  LLM để agent hiểu đang nói về ai. Che bằng code trước khi gửi LLM: SĐT, email, CCCD,
  địa chỉ, biển số, tài khoản Zalo/Messenger. Không dùng định danh để chấm điểm. Chỉ
  lưu cách xưng hô (anh/chị) và tỉnh/thành; không lưu tuổi.
- **Không phân biệt đối xử:** thuộc tính nhân khẩu và nhãn xã hội (nghề nghiệp,
  trường học…) không là feature chấm điểm; chỉ được dùng làm *căn cứ* cho trục Tài
  chính hoặc Gia đình. Không lưu thu nhập, bản mệnh (suy ra tuổi), khoảng cách tới
  showroom; chỉ lưu màu muốn / màu kiêng.
- **Không mất dữ liệu:** không xoá thật; ghi chép gốc chỉ thêm, không sửa; mọi thay
  đổi trường có lịch sử (cũ, mới, lúc nào, từ tin nhắn nào) và hoàn tác được.
- **Kiểm soát chi phí:** xử lý hàng loạt (migrate) chạy theo lô, báo cáo được tổng
  chi phí.
- **HITL:** con người là người liên lạc với khách; hệ thống không gửi gì ra ngoài.
