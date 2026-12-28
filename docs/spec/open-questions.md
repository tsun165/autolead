# Câu hỏi mở, điểm yếu đã biết, bộ trường MVP

## 8. Câu hỏi mở

Thứ tự bàn theo số.

| # | Câu hỏi | Hạn chốt |
|---|---|---|
| 1 | **Eval:** đã chốt ở ADR-007 (nguồn nhãn), ADR-009 (khung 2 cấp, bộ kịch bản, người chấm); metric và ngưỡng đề xuất ở `goals.md` (thuật ngữ chuẩn, RAGAS cho phần agent và hỏi đáp). Còn mở: ⚠️ PO rà từng ngưỡng, giá trị *k* của pass^k, thang chấm giải thích | Khi viết `docs/testing.md` |
| 2 | ✅ **Câu trả lời của agent trong chat:** đã chốt — xem "Khuôn dạng trả lời của agent" ở `chat.md` | 2026-10-02 |
| 3 | ✅ **Hồ sơ lead:** đã chốt ở ADR-023 — bộ trường tối thiểu bên dưới; "người cùng quyết định" là cột 4 giá trị; khung `summary_md` giữ 6 mục cho MVP | 2026-10-02 |
| 4 | ✅ **Tình huống khó:** đã chốt — "Quy tắc ghi dữ liệu qua chat" và "Hồ sơ ngoài lề" ở `chat.md`; khách cũ và mới dùng chung barem, chung đường ống | 2026-10-02 |
| 5 | ✅ **Các việc agent làm được:** đã chốt (ADR-013) — thêm lead · kể thông tin · ghi sự kiện mua / đánh dấu `invalid` · hoàn tác · hỏi về một khách · hỏi để xác nhận · hỏi xuyên nhiều khách. Hỏi đáp mẫu xe, khuyến mại: future work | 2026-10-02 |
| 6 | ✅ Khuôn dạng transcript (MVP: có sẵn, gắn nhãn người nói); đọc ảnh bằng VLM là Could (ADR-043) — đã chốt ở ADR-049: VLM local mặc định (llama-server Vintern), VLM ngoài máy phải bật `VLM_ALLOW_REMOTE` | 2026-10-13 |
| 7 | **Lõi chấm điểm:** hướng đã chốt ở ADR-006. Còn mở: giá trị *k*, bảng điểm rule cụ thể. ⚠️ Xem "Điểm yếu đã biết" bên dưới | Cùng câu 3 |
| 8 | **Guardrails chi tiết:** danh sách cuối, bộ 10 case red-team, ngưỡng chặn | Cùng câu 4 |
| 9 | ✅ **Danh mục mẫu xe và khuyến mại:** chọn mẫu xe quan tâm; giá, màu, tồn kho, khuyến mại xem ở màn Danh mục (ADR-025), tồn kho hỏi được qua chat (US-12). Gợi ý mẫu xe theo nhu cầu, khuyến mại ảnh hưởng điểm, hỏi đáp qua chat: future work (cần research chính sách khuyến mại) | 2026-10-02 |
| 10 | ✅ **Vòng đời lead:** đã chốt ở ADR-015 — một khách = một lead, luôn mở | 2026-10-02 |
| 11 | ✅ **User stories + AC (`user-stories.md`):** đã duyệt. **Mục tiêu (`goals.md`):** giữ nháp, thực nghiệm và chốt ở cuối (không ảnh hưởng luồng AI) | User stories: 2026-10-02 · Mục tiêu: cuối dự án |
| 12 | **Giao diện admin cho barem:** admin xem và phát hành barem trên giao diện thế nào (tư vấn viên không có quyền xem). MVP chỉ có file cấu hình + script | Sau MVP |
| 13 | ✅ **Trạng thái chu kỳ mua:** đã chốt ở ADR-018 — không có trạng thái; tag + điểm tự chìm, tự nổi | 2026-10-02 |
| 14 | ✅ **Thời điểm dự định mua:** đã chốt ở ADR-018 — tư vấn viên ước lượng và chịu trách nhiệm; mơ hồ thì vào `summary_md` kèm ngày | 2026-10-02 |
| 15 | **Nhiều tư vấn viên:** lead bị một tư vấn viên ẩn hiện lại khi khách liên hệ tư vấn viên khác — tư vấn viên mới thấy lịch sử của người trước tới đâu? Cần đối chiếu ADR-008 (dữ liệu đại lý về hãng chỉ ở dạng ẩn danh) và luật dữ liệu cá nhân | Sau MVP |

### ⚠️ Điểm yếu đã biết: business logic của lõi chấm điểm

Barem chấm điểm cần người có chuyên môn bán ô tô; hiện chỉ có PO, business logic
chấm còn yếu. Phần dưới đây là **mock** (PO + AI gợi ý, ADR-007), cần bổ sung và
kiểm chứng ở các lần sau. (Khách cũ không phải điểm yếu riêng: họ chỉ là lead chưa
từng được chấm, đi qua cùng barem.)

**MVP chạy barem mock v0** tại `config/scoring/v0.yaml` (ADR-022): số đã tinh chỉnh
qua cross-check Gemini + ChatGPT, vẫn là giả định. Barem chính xác là **future work**.
Điểm là mức ưu tiên vận hành, **không phải xác suất mua**.

| Phần | Hiện trạng | Cần bổ sung |
|---|---|---|
| Trọng số từng tín hiệu (4 trục + hành vi) | mock | căn cứ từ chuyên gia hoặc dữ liệu sự kiện mua |
| Ngưỡng hot / warm / cold | mock | như trên |
| Huỷ cọc có trừ điểm không, trừ bao nhiêu | mock | như trên |
| Ngưỡng độ gấp theo ngày dự kiến mua (vd. còn bao nhiêu ngày thì tính là gấp) | mock | như trên |
| Biên độ chỉnh *k* của LLM | mock: ±5 | đo độ ổn định, so với nhãn chuyên gia |
| Tín hiệu đặc thù thị trường xe điện Việt Nam | có research, chưa kiểm chứng | mùa vụ (giáp Tết, tháng 7 âm lịch), lệ phí trước bạ, cuối tháng, trả góp, đổi xe cũ — xem research mục 6 |

Cách đóng điểm yếu: phỏng vấn tư vấn viên hoặc quản lý showroom thật · fit lại
trọng số khi đủ sự kiện mua (ADR-015) · mỗi lần đổi bảng điểm ghi căn cứ vào ADR.

**Đề xuất từ cross-check để người có chuyên môn business xem (future work, ADR-022):**

- Thêm giá trị "đã hẹn lái thử" cho mốc hành vi (ChatGPT).
- Tách kết quả liên lạc: nghe máy · không nghe · hẹn gọi lại · từ chối mua (ChatGPT).
- Khách từ chối: thay −30 bằng trần điểm (vd. tối đa 20) cho tới khi có tín hiệu
  tích cực mới hơn — hiện khách từ chối sau khi đã cọc vẫn có thể ở mức warm (Gemini +
  ChatGPT).
- Hiện mốc hành vi thành tag trên bảng lead, tách giai đoạn bán hàng khỏi điểm (ChatGPT).
- Trường mới: đổi xe cũ (trade-in), tiến độ vay (cả hai).
- Tín hiệu ứng viên: màu khách thích đang hết hàng cho mẫu khách quan tâm — màu thích
  chỉ nằm trong `summary_md` (ADR-026), muốn dùng phải tách lại thành dữ liệu có cấu trúc.
- Mùa vụ, chính sách thuế là bối cảnh thị trường, không cộng vào điểm cá nhân; xe điện
  được miễn lệ phí trước bạ tới hết 2030 theo ChatGPT dẫn NĐ 202/2026/NĐ-CP — chưa
  kiểm chứng.
- Khi hiệu chỉnh bằng dữ liệu thật: tránh data leakage — tín hiệu phải xảy ra trước
  thời điểm chấm, nhãn xảy ra sau (ChatGPT).

**Bộ trường tín hiệu tối thiểu MVP (ADR-013 — chốt lại khi thiết kế data model):**

Nguyên tắc: chỉ tạo trường có cấu trúc khi barem dùng để chấm hoặc bảng lead cần lọc,
sắp xếp; còn lại vào `summary_md`. Bóc tách chi tiết hơn là future work cho người có
chuyên môn bán xe.

| Trục | Trường | Giá trị |
|---|---|---|
| Tài chính | khả năng chi trả | chưa rõ · chưa đủ · đủ nếu vay · đủ trả thẳng |
| Gia đình đồng thuận | người cùng quyết định (theo vai trò, không lưu quan hệ) | chưa rõ · tự quyết · có, chưa tham gia · có, đã tham gia |
| Mong muốn | mẫu xe quan tâm | một hoặc nhiều mẫu từ danh mục · chưa rõ |
| Thời điểm | ngày dự kiến mua (tuyệt đối) + ngày ghi (ADR-019) | ngày · chưa rõ. Barem quy ra độ gấp theo hôm nay |
| Hành vi | mốc đã qua (kèm ngày xảy ra) | đã lái thử · đã đặt cọc. Sự kiện "huỷ cọc" gỡ mốc đặt cọc khỏi tín hiệu hiện tại (RAW giữ) |
| Liên lạc | lần gần nhất | thời gian + kết quả (nghe máy · không nghe · từ chối) |
