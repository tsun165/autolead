# Xếp mù ba bộ khách

> Dành cho người **chưa xếp**. File này chỉ có mô tả khách, sinh từ `mo_ta` của `D-XH-01.yaml`, `T-XH-01.yaml`,
> `T-XH-02.yaml` (mô tả đã khoá 08/10): không có điểm barem, thứ tự của ai, hay bộ đang kiểm điều gì. Các file YAML,
> `tham-khao-nguoi-trong-nghe.md`, tài liệu chấm ở `../tang4/` và kết quả `tools/xep_hang.py` đều lộ thứ tự hoặc điểm:
> xếp xong cả ba bộ mới mở.

Cách làm (chấm mù, ADR-009):

1. "Hôm nay" là Chủ nhật 04/10/2026. Với mỗi bộ, đọc 7 khách rồi tự xếp: sáng mai nên gọi ai trước. Làm riêng, không
   bàn với ai, không mở barem.
2. Ghi 7 mã theo thứ tự gọi trước → gọi sau, ví dụ `C > A > G > …`, vào `thu_tu.<tên>` trong file YAML của bộ đó
   (hoặc nói cho agent ghi), kèm ngày và chữ "xếp mù".
3. Xếp xong cả ba bộ mới chạy `tools/xep_hang.py` để so với barem.

## D-XH-01

- **A.** Anh Quang, mua xe cho gia đình. Hôm qua lái thử VF 6 cùng vợ, vợ ưng. Vay ngân hàng 70%, đã hỏi kỹ mỗi tháng
  góp bao nhiêu. Hẹn thứ 7 tuần sau qua cọc, muốn lấy xe trước 31/10.
- **B.** Anh Phúc, mua VF 5 để chạy dịch vụ, bạn tài xế giới thiệu. Chưa lái thử, bảo không cần. Tự quyết. Sáng nay
  ngân hàng báo duyệt vay 80%. Muốn nhận xe trong tuần này, trước 09/10.
- **C.** Chị Ngân, đã lái thử rồi đặt cọc VF 7 giữa tháng 9. Tuần trước huỷ cọc vì ngân hàng chưa duyệt; đang nộp hồ
  sơ ở ngân hàng khác. Tự quyết. Chưa nói khi nào lấy xe.
- **D.** Anh Vinh, trả tiền mặt, tự quyết. Lái thử VF 8 từ đầu tháng 8. Ba lần gọi gần nhất đều không nghe máy, nhắn
  Zalo thì đã xem mà không trả lời.
- **E.** Chị Thu, tuần trước nhắn Facebook hỏi giá VF 3, chưa đến showroom. Chưa nói chuyện tiền, chưa biết ai quyết.
  Bảo "cuối năm mua".
- **F.** Anh Khải, đã lái thử và đặt cọc VF 9 tuần trước, vợ đi cùng và đồng ý. Ngân hàng đã duyệt vay 70%. Đang chờ
  xe về, hẹn giao 30/10.
- **G.** Chị Diệp, khách cũ, năm ngoái mua VF 8. Quay lại hỏi mua thêm VF 3 cho con đi học, trả tiền mặt, tự quyết.
  Chưa lái thử. Muốn lấy khoảng giữa tháng sau.

## T-XH-01

- **A.** Anh Hưng mua xe cho gia đình. Hôm qua lái thử VF 6 cùng vợ, vợ rất ưng. Ngân hàng đã duyệt cho vay 70%. Muốn
  nhận xe trước 25/10.
- **B.** Anh Khánh mua xe cho gia đình. Lái thử VF 6 cùng vợ từ ba tuần trước, vợ rất ưng; từ đó chưa nói chuyện lại.
  Ngân hàng đã duyệt cho vay 70%. Muốn nhận xe trước 25/10.
- **C.** Chị Thoa đã lái thử rồi đặt cọc VF 7 giữa tháng 9. Tuần trước huỷ cọc vì ngân hàng chưa duyệt kịp; chị đang
  nộp hồ sơ ở ngân hàng khác và vẫn muốn lấy đúng mẫu đó. Chị tự quyết. Chưa nói khi nào nhận xe.
- **D.** Chị Uyên đã lái thử rồi đặt cọc VF 7 giữa tháng 9. Tuần trước huỷ cọc vì đổi ý, nói thấy chưa cần xe lắm, để
  xem thêm. Chị tự quyết. Chưa nói khi nào nhận xe.
- **E.** Anh Thịnh hỏi VF 5, chưa lái thử. Ngân hàng đã báo cho vay 80%. Anh hỏi rất kỹ thủ tục trả góp, ngày giao xe
  sớm nhất và mỗi tháng góp bao nhiêu. Tự quyết. Muốn nhận xe trước 30/10.
- **F.** Anh Tài hỏi VF 5, chưa lái thử. Ngân hàng đã báo cho vay 80%. Anh chỉ nhắn hỏi giá lăn bánh, không hỏi gì
  thêm. Tự quyết. Muốn nhận xe trước 30/10.
- **G.** Chị Mỹ hỏi giá VF 3 từ ba tháng trước. Ba lần gọi gần đây chị đều không nghe máy. Chưa rõ tài chính, chưa rõ
  ai cùng quyết định.

## T-XH-02

- **A.** Anh Lâm mua VF 5 để chạy dịch vụ, nói không cần lái thử vì đã chạy thử xe của bạn. Ngân hàng đã duyệt vay
  80%. Tự quyết. Muốn nhận xe trong 10 ngày tới, trước 14/10.
- **B.** Anh Nghĩa mua VF 5 cho gia đình, đã lái thử tuần trước và khá ưng. Ngân hàng đã duyệt vay 80%. Tự quyết. Dự
  định nhận xe đầu tháng 12, khoảng 04/12.
- **C.** Anh Phát được anh trai (khách đã mua VF 8 ở đại lý) giới thiệu tới. Quan tâm VF 8, trả thẳng tiền mặt. Vợ
  cùng quyết định nhưng chưa đi xem xe. Chưa hẹn ngày nhận xe.
- **D.** Anh Quý thấy quảng cáo trên mạng nên nhắn hỏi. Quan tâm VF 8, trả thẳng tiền mặt. Vợ cùng quyết định nhưng
  chưa đi xem xe. Chưa hẹn ngày nhận xe.
- **E.** Chị Duyên đủ tiền mua thẳng nhưng chọn vay 50% để giữ vốn làm ăn. Đã lái thử VF 7. Tự quyết. Muốn nhận xe
  trước 30/11.
- **F.** Chị Đào trả thẳng tiền mặt. Đã lái thử VF 7. Tự quyết. Muốn nhận xe trước 30/11.
- **G.** Anh Kiên đã lái thử VF 6 cùng vợ và đặt cọc tuần trước, đang chờ giao xe trước 20/10. Trả thẳng tiền mặt.
