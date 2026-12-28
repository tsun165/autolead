# Phạm vi: non-goals và MoSCoW

## 4. Non-goals

- Không gom lead đa kênh tự động, không phân bổ lead, không soạn hay gửi tin cho
  khách. Tư vấn viên tự liên lạc ngoài hệ thống.
- Không chấm điểm theo tuổi, giới tính, nơi ở hay nhãn xã hội.
- Không xoá thật dữ liệu lead, kể cả lead nguội lâu ngày (không tự xoá theo thời hạn).
- Không tự động đổi bộ luật chấm điểm theo thời gian thực; mọi thay đổi qua người
  duyệt và phát hành theo phiên bản.
- MVP: không nhiều tư vấn viên, không vai trò quản lý. Đăng nhập chỉ là một tài khoản chung
  để chặn truy cập bản live (ADR-031), không phân quyền. Admin hệ thống
  (PO) chỉ thao tác qua file cấu hình và script, chưa có giao diện admin.
- MVP: transcript từ ảnh chụp hội thoại có sẵn trong hệ thống (dữ liệu mock). Đọc ảnh
  bằng VLM là Could (ADR-043), xem bảng MoSCoW.
- MVP: không hỏi đáp chính sách mẫu xe, bảo hành, khuyến mại qua chat (cần research
  chính sách khuyến mại).
- MVP: không hiển thị lại hay nối tiếp phiên chat cũ (xem "Phiên chat" ở `chat.md`).
- MVP: không cảnh báo chủ động; quan trắc lead bằng sắp xếp, lọc bảng lead và hỏi
  qua chat.
- MVP: không dùng vector DB. Truy vấn xuyên khách chỉ vài khách, SQL + full-text đủ.
- MVP: dữ liệu mock, chưa có bước xin khách đồng ý cho xử lý dữ liệu bằng AI; triển
  khai thật cần bổ sung (NĐ 13/2023, Luật 91/2025/QH15).

## 6. Phạm vi (MoSCoW)

| Feature | Mức | Ghi chú |
|---|---|---|
| Danh sách lead: thông tin, điểm, hạng hot/warm/cold, lý do | Must | Màn hình chính (màn Lead), chỉ để xem. Một cột thẻ ngang, chỉ cuộn dọc (`docs/diagrams/ui-wireframe.md`) |
| "Liên lạc gần nhất": thời gian tương đối | Must | Hiện trên thẻ lead, chỉ thời gian; kết quả (nghe máy, không nghe…) vẫn lưu, hỏi qua chat (PO chốt 2026-10-02). Lọc theo số ngày (vd. hot mà quá 7 ngày chưa liên lạc) hỏi qua chat (US-08), giao diện không có bộ lọc này. Không ảnh hưởng điểm |
| Bộ kịch bản eval dùng chung cho agent và sản phẩm | Must | 30–50 kịch bản, chi tiết ADR-009 |
| Chấm điểm theo 4 trục (Tài chính · Gia đình đồng thuận · Mong muốn · Thời điểm — ADR-012) + tín hiệu hành vi, có giải thích | Must | Lý do trích căn cứ (ngày, nguồn). MVP dùng barem mock v0; barem chính xác là future work |
| Danh mục mẫu xe điện hiện có (màu, giá và số lượng còn theo từng màu) và chương trình khuyến mại | Must | Do hãng cung cấp; MVP dùng dữ liệu mock. Dùng để chọn "mẫu xe quan tâm". Xem ở màn hình thứ hai "Danh mục" (US-11, ADR-025); thẻ lead không có hover. Không qua LLM |
| Thẻ chi tiết khách | Must | Phần mở rộng của thẻ lead: `summary_md` (dòng hiện hành) · tối đa 5 lý do bằng lời (không điểm thành phần, không barem). Mở / đóng từng thẻ hoặc tất cả cùng lúc. Lấy từ DB, không gọi LLM. Bố cục: wireframe mục 1b. Rào cản, tín hiệu, khuyến mại khớp, lịch sử không hiện trên thẻ (PO bỏ 2026-10-02) — tra qua chat |
| Bộ luật chấm điểm là cấu hình có phiên bản, "do hãng cung cấp" | Must | Mỗi điểm ghi lại phiên bản luật đã dùng. Chỉ admin xem được; tư vấn viên không có quyền xem (US-10) |
| Giao diện admin sửa, chạy thử, phát hành barem | Won't (MVP) | Thiết kế xong (ADR-038): admin sửa, người khác duyệt, what-if trước khi phát hành; code sau |
| Màn chi tiết khách + timeline lịch sử | Must | US-13, ADR-034. Overlay trên danh sách, chỉ xem |
| Gom "ứng viên xu hướng" từ chat | Could | Ý không khớp trường nào → danh sách gom nhóm, có số lần và sự kiện mua đi kèm. Chỉ để đọc, không đổi điểm |
| Tự học lại trọng số từ dữ liệu | Won't (MVP) | Future work, dùng để pitch vòng lặp dữ liệu |
| Chat với agent (sidebar bên phải, đóng/mở được, nội dung co lại nhường chỗ) để thêm, cập nhật lead | Must | Cổng ghi dữ liệu duy nhất |
| Chat hỏi về một khách (fact, tổng quan, vì sao điểm như vậy, hỏi để xác nhận) | Must | PII không đi qua LLM. Fact lịch sử trích nguyên văn từ RAW kèm ngày; không có thì nói "chưa có ghi chép", không đoán |
| Chat hỏi xuyên nhiều khách (lọc theo tín hiệu, vd. "khách nào lái thử tuần này") | Must | SQL + full-text, không vector DB |
| Chat hỏi tồn kho: mẫu xe nào còn màu gì, bao nhiêu chiếc, giá từng màu | Must | US-12. Agent gọi tool tồn kho (dữ liệu từ DB, không đoán); không có PII nên được qua LLM |
| Agent ReAct (LLM tự gọi tool nhiều bước) | Must | ADR-032 (thay router ADR-028): LLM chỉ suy luận, backend nghiệp vụ, reply dạng khối, streaming status (ADR-037) |
| Chat hỏi khuyến mại hiện có (theo mẫu xe, theo khách) | Must | US-12, tool `get_promotions` đọc DB |
| Chat hỏi đáp bảo hành, chính sách | Won't (MVP) | Future work, cần research chính sách |
| Hiện bảo hành, hậu mãi của mẫu xe | Won't (MVP) | Future work. Cột `car_models.warranty_text`, `aftersales_text` đã có trong DB, để sẵn |
| Tìm kiếm text trong khung chat của phiên hiện tại | Must | Tìm trên giao diện, không gọi LLM, không tốn token |
| Guardrails nhiều lớp (prompt + code) | Must | 7 lớp, ADR-039: rate limit · che PII + chặn injection + kiểm cú pháp kênh ở input · `<data>` · kiểm claim trong tool · HITL bằng nút · khoá schema output · điều kiện dừng. Chứng minh bằng báo cáo red-team và quét PII |
| Governance: audit `agent_runs`, nút "Báo sai", trang `/privacy`, xoá log sau 90 ngày | Must | ADR-039 |
| Vòng đời lead luôn mở (ADR-015): ghi sự kiện "đã mua" (tính từ lúc nhận xe; đặt cọc chỉ là mốc hành vi) / "mua hãng khác"; chỉ đánh dấu `invalid` (trùng, rác) mới đóng | Must | Sau sự kiện mua, tín hiệu về "chưa rõ" cho chu kỳ mới, lần mua vào Lịch sử mua. Không có trạng thái chu kỳ mua (ADR-018): mọi lead trừ `invalid` hiện trên bảng, lead vừa mua có tag "Đã mua MM/YYYY" / "Mua hãng khác MM/YYYY", điểm thấp nên tự chìm, có tín hiệu mới thì tự nổi; Lead `invalid` không hiện trên màn Lead |
| Ẩn lead khỏi màn hình tư vấn viên (khi tư vấn viên đòi "xoá") | Must | ADR-020. Chỉ ẩn trên giao diện của tư vấn viên đó; server nhà cung cấp lưu đầy đủ. Hiện lại khi có tương tác mới với khách (MVP: thêm lead trùng SĐT); future: khi khách liên hệ tư vấn viên khác trong hệ thống |
| Transcript từ ảnh chụp hội thoại (nguồn "ảnh", ADR-036), gắn nhãn người nói | Must | Có sẵn trong hệ thống (mock), đi qua đường ống để tổng hợp vào `summary_md`. Mọi trích xuất trỏ về transcript gốc. Dán ảnh vào chat → VLM đọc ra transcript: dòng "Đọc ảnh chụp đoạn chat bằng VLM" |
| Migrate toàn bộ bảng khách cũ của đại lý từ đầu | Won't (MVP) | **Hoãn sau MVP** (PO chốt 2026-10-02, ADR-027): dữ liệu mock nạp thẳng dạng đã xử lý. Thiết kế khi làm: script chạy một lần trên dữ liệu mock (US-09). Giữ nguyên văn ghi chú, trích tín hiệu, tạo hồ sơ ngoài lề. Thêm qua chat chỉ để bổ sung phần bị sót |
| Lịch sử thay đổi và hoàn tác | Must | Phục vụ "không mất dữ liệu" và giải thích thay đổi điểm |
| Nạp khách từ file Excel (nguồn `spreadsheet`) qua nút "+" ở khung chat | Should | ADR-043, ADR-045. ⚠️ Bản thô sơ cho demo: chỉ happy case trên file mock, chưa khẳng định đúng domain (file thật của đại lý chưa kiểm chứng); khám phá thêm là future work. Tư vấn viên duyệt trước khi ghi RAW |
| Đọc ảnh chụp đoạn chat bằng VLM (nguồn `image`) qua nút "+" ở khung chat | Could | ADR-043, ADR-049 (đã làm 13/10). Research: tài liệu nội bộ. Code gán người nói, VLM chỉ chép chữ; tư vấn viên duyệt transcript rồi gửi vào chat. VLM mặc định Vintern local (llama-server); bản live tắt mục này khi không có VLM |
| Landing page giới thiệu AutoLead trước màn đăng nhập | Must | ADR-044, ưu tiên cao nhất trước Demo Day |
| Tour hướng dẫn lần đầu đăng nhập (màn Lead, sidebar chat, cú pháp kênh `[..]`), 0 token | Must | ADR-044, ưu tiên cao nhất. Có nút bỏ qua, xem lại ở menu avatar |
| Trang hướng dẫn sử dụng riêng (thay câu nhắc trong chat, 0 token) | Won't (MVP) | Future work; MVP dùng tour lần đầu (ADR-044) |
| Giọng trả lời theo cá tính tư vấn viên (nhí nhảnh, sang trọng…) | Won't (MVP) | Future work; chỉ đổi cách diễn đạt, không đổi số liệu, khối, trích dẫn |
| Dark mode, responsive | Should | Làm sau đợt AI Core; cần sửa wireframe (đang chỉ desktop, 2 màu) |
| Hiện mức độ đóng góp của từng lý do (●●○) cho tư vấn viên; con số chính xác cho vai trò quản lý/hãng | Won't (MVP) | Future work (ADR-014). MVP chỉ nêu lý do bằng lời, thứ tự ngầm cho biết nặng nhẹ |
| Gợi ý tạo lead từ lời giới thiệu trong ghi chú (vd. "em vợ anh Minh cũng muốn mua") | Won't (MVP) | Future work. MVP: câu được ghi vào hồ sơ người giới thiệu; tư vấn viên tự tạo lead mới (US-03, phải có mô tả) |
| Hành động gợi ý (next best action) | Won't (MVP) | Future work, nếu làm thì chỉ khi tư vấn viên chủ động hỏi — tránh làm thui chột kỹ năng tư vấn |
| Nhiều tư vấn viên, tài khoản riêng, phân quyền | Won't (MVP) | Future work. MVP có một tài khoản chung (ADR-031) |
| Xoá thật theo yêu cầu của khách | Won't (MVP) | Ghi trong thiết kế: xoá định danh, giữ tín hiệu ẩn danh |
