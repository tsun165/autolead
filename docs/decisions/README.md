# Nhật ký quyết định (ADR)

> Mỗi ADR một file `ADR-xxx.md`. Muốn đổi quyết định cũ thì thêm ADR mới, ghi "Thay
> ADR-xxx", không sửa ADR cũ; cập nhật cột Trạng thái ở bảng dưới.

<!--
# ADR-xxx — Tiêu đề — YYYY-MM-DD
**Bối cảnh:** …
**Phương án:** A … · B …
**Quyết định:** …
**Hệ quả:** (+) … · (−) …
-->

## Mục lục (mới nhất ở trên)

| ADR | Tiêu đề | Ngày | Trạng thái |
|---|---|---|---|
| [053](ADR-053.md) | Câu dẫn do agent viết (`respond(lead)`), khối ghi thu gọn; phép kiểm số / tên bằng code; bật / tắt `CHAT_LEAD_SENTENCE` | 2026-10-16 | Hiệu lực, **mặc định tắt** (eval 16/10 không đạt); bổ sung ADR-032, ADR-037 |
| [052](ADR-052.md) | Lọc khách theo mẫu xe (có mốc / hẹn lấy xe → mốc của mẫu đó; không → mẫu quan tâm) và theo số ngày chưa liên lạc | 2026-10-16 | Hiệu lực; bổ sung US-08; 17/10: cọc không nêu thời gian = cọc còn hiệu lực |
| [051](ADR-051.md) | Judge của eval là gpt-4o (ngoại lệ ADR-033: cùng nhà OpenAI với gpt-oss; không dùng số judge để so gpt-4o với gpt-oss) | 2026-10-16 | Hiệu lực; bổ sung ADR-033, ADR-046 |
| [050](ADR-050.md) | Lọc khách đã cọc theo ngày dự kiến lấy xe (hôm nay / ngày mai / tuần này / tuần sau) trên trường thời điểm mua; code quy đổi khoảng ngày; `since_days = 0` là hôm nay | 2026-10-16 | Hiệu lực; bổ sung US-08 |
| [049](ADR-049.md) | Đọc ảnh chụp đoạn chat: VLM local mặc định (API kiểu OpenAI, VLM ngoài máy phải bật cờ), code tách bong bóng + gán người nói, TVV duyệt rồi gửi vào chat (`source = image`) | 2026-10-13 | Hiệu lực; bổ sung ADR-043 |
| [048](ADR-048.md) | Đọc ghi chú: ý định bị cắt khỏi trích dẫn, ghi chú không dấu, tóm tắt cấm; bổ sung cho ngày của mốc (A2.4, A2.7, A2.9, A2.1) | 2026-10-09 | Hiệu lực; thay một phần cách kiểm nguyên văn của 032, 039 |
| [047](ADR-047.md) | Trực quan hoá luồng AI: các bước trong chat + sơ đồ luồng, đo thời gian từng bước và TTFT | 2026-10-11 | Hiệu lực; bổ sung ADR-037 |
| [046](ADR-046.md) | Vai LLM `import` riêng (chain, timeout, token); agent + json = gpt-oss-120b, import = DeepSeek-V4-Flash; judge để sau | 2026-10-09 | Hiệu lực; bổ sung ADR-033 |
| [045](ADR-045.md) | Nạp Excel: dòng hợp lệ (tên + kênh + nhu cầu), một RAW mỗi dòng, trạng thái không ghi mốc, chạy nền | 2026-10-09 | Hiệu lực; trùng khách chốt 11/10 (hỏi gộp); còn mở: phản hồi khi thiếu |
| [044](ADR-044.md) | Landing page và tour hướng dẫn lần đầu đăng nhập, ưu tiên cao nhất | 2026-10-09 | Hiệu lực |
| [043](ADR-043.md) | Nạp Excel (Should) và đọc ảnh chat bằng VLM (Could), nút "+" ở khung chat | 2026-10-09 | Hiệu lực |
| [042](ADR-042.md) | Chống ghi trùng mốc trong cùng ngày: ghi chú y hệt bỏ qua, khác câu thì hỏi lại | 2026-10-04 | Hiệu lực; xét theo ngày xảy ra của mốc từ 09/10 (`chat.md`) |
| [041](ADR-041.md) | Họ tên đầy đủ và đổi tên gọi qua cú pháp ngoặc | 2026-10-04 | Hiệu lực |
| [040](ADR-040.md) | Fallback theo từng điểm hỏng, không fallback âm thầm | 2026-10-04 | Hiệu lực |
| [039](ADR-039.md) | Guardrail 7 lớp và AI governance | 2026-10-04 | Hiệu lực; kiểm nguyên văn không phân biệt dấu từ 048 |
| [038](ADR-038.md) | Chỉnh sửa, bổ sung barem: admin sửa, người khác duyệt, chạy thử trước khi phát hành | 2026-10-04 | Thiết kế, chưa code |
| [037](ADR-037.md) | Reply dạng khối, streaming SSE status + khối đã kiểm, lỗi có cấu trúc | 2026-10-04 | Hiệu lực |
| [036](ADR-036.md) | Nguồn dữ liệu: ghi chú · chat · ảnh (· bảng tính) | 2026-10-04 | Hiệu lực |
| [035](ADR-035.md) | Kênh liên lạc nhập bằng cú pháp ngoặc vuông; tạo khách và trùng khách | 2026-10-04 | Hiệu lực |
| [034](ADR-034.md) | `summary_md`: dòng cũ ẩn trên thẻ, lịch sử theo timeline, "quay lại như cũ" | 2026-10-04 | Hiệu lực |
| [033](ADR-033.md) | LLM gateway nhiều provider, tracing, ổn định điểm | 2026-10-04 | Hiệu lực; phần ±k là thiết kế, future work (16/10); judge ngoại lệ ở ADR-051 |
| [032](ADR-032.md) | Agent ReAct phân tầng: LLM suy luận, backend nghiệp vụ, frontend hiển thị | 2026-10-04 | Hiệu lực; kiểm nguyên văn không phân biệt dấu từ 048 |
| [031](ADR-031.md) | Đăng nhập Supabase Auth, một tài khoản, form điền sẵn | 2026-10-03 | Hiệu lực; 11/10 form thay bằng nút "Dùng thử bản demo" |
| [030](ADR-030.md) | `summary_md`: bản vá từng dòng, đồng bộ | 2026-10-03 | Hiệu lực; cách hiển thị + `same_as` bổ sung bởi 034 |
| [029](ADR-029.md) | Deploy: Supabase · Render (Docker image) · Vercel | 2026-10-03 | Hiệu lực |
| [028](ADR-028.md) | Agent chat: router có cấu trúc, đường nâng lên ReAct sau | 2026-10-02 | Thay bởi 032 (giữ các guardrail code) |
| [027](ADR-027.md) | Dữ liệu mock: dạng đã xử lý, sinh tuần tự, hội đồng AI viết ghi chú | 2026-10-02 | Hiệu lực |
| [026](ADR-026.md) | Bỏ bảng màu thích / ghét của khách | 2026-10-02 | Hiệu lực |
| [025](ADR-025.md) | Giá theo màu và màn hình danh mục xe, khuyến mại | 2026-10-02 | Hiệu lực |
| [024](ADR-024.md) | Màu xe có cấu trúc, gắn tồn kho theo mẫu | 2026-10-02 | Hiệu lực; giá chuyển sang biến thể màu bởi 025; bỏ `lead_color_prefs` bởi 026 |
| [023](ADR-023.md) | Data model MVP | 2026-10-02 | Hiệu lực |
| [022](ADR-022.md) | Barem mock v0: chỉ tinh chỉnh số trên trường có sẵn | 2026-10-02 | Hiệu lực |
| [021](ADR-021.md) | Kiến trúc tổng thể và công nghệ chính | 2026-10-02 | Hiệu lực |
| [020](ADR-020.md) | "Xoá" của tư vấn viên là ẩn khỏi màn hình của họ, dữ liệu giữ nguyên | 2026-10-02 | Hiệu lực |
| [019](ADR-019.md) | Thời điểm mua lưu ngày tuyệt đối, barem tính độ gấp theo hôm nay | 2026-10-02 | Hiệu lực |
| [018](ADR-018.md) | Không trạng thái chu kỳ mua; thời điểm mua do tư vấn viên ước lượng | 2026-10-02 | Hiệu lực; phần "không tự cho hết hạn" thay bởi 019 |
| [017](ADR-017.md) | Tên gọi của khách được đi qua LLM, che các định danh còn lại | 2026-10-02 | Hiệu lực |
| [016](ADR-016.md) | Tách docs thành thư mục, mỗi thư mục có README bản đồ | 2026-10-02 | Hiệu lực |
| [015](ADR-015.md) | Lead luôn mở, "đã mua" là sự kiện | 2026-10-02 | Hiệu lực; bộ lọc chu kỳ mua thay bởi 018 |
| [014](ADR-014.md) | Tư vấn viên thấy lý do, không thấy con số | 2026-10-02 | Hiệu lực |
| [013](ADR-013.md) | MVP tối giản: 6 trường tín hiệu, chat quanh dữ liệu lead | 2026-10-02 | Hiệu lực |
| [012](ADR-012.md) | 4 trục tiếng Việt, tài chính co giãn; đối chiếu research | 2026-10-02 | Hiệu lực |
| [011](ADR-011.md) | Một đường ống cho mọi text; tư vấn viên chỉ thêm, hệ thống suy ra | 2026-10-02 | Hiệu lực |
| [010](ADR-010.md) | Cột "Liên lạc gần nhất" thay cờ độ mới | 2026-10-02 | Hiệu lực |
| [009](ADR-009.md) | Eval 2 cấp, một bộ kịch bản dùng chung | 2026-10-02 | Hiệu lực |
| [008](ADR-008.md) | Hãng xe sở hữu bộ luật, cập nhật qua người duyệt theo phiên bản | 2026-10-02 | Hiệu lực; bổ sung bởi 014; nhãn `won`/`lost` thay bởi 015 |
| [007](ADR-007.md) | Bộ luật chấm và golden set do PO làm (mock chuyên gia) | 2026-10-02 | Hiệu lực |
| [006](ADR-006.md) | Lõi chấm điểm lai: rule là nền, LLM chỉnh có giới hạn | 2026-10-02 | Hiệu lực; cờ độ mới thay bởi 010 |
| [005](ADR-005.md) | Hồ sơ ngoài lề là markdown trong DB | 2026-10-01 | Hiệu lực |
| [004](ADR-004.md) | Không xoá thật, đóng lead kèm lý do | 2026-10-01 | Thay một phần bởi 015 (không đóng lead khi mua) |
| [003](ADR-003.md) | Khung tín hiệu BANT, không chấm theo nhân khẩu | 2026-10-01 | Thay một phần bởi 012 (tên trục, tài chính co giãn) |
| [002](ADR-002.md) | Đề VFO2O-02, thu hẹp về chấm điểm lead | 2026-10-01 | Hiệu lực |
| [001](ADR-001.md) | Tài liệu tinh gọn, một nguồn luật cho agent | 2026-10-01 | Hiệu lực; cấu trúc thư mục bổ sung bởi 016 |
