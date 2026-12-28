# Hành vi chat và hồ sơ ngoài lề (thuộc §6 Phạm vi)

> Cập nhật đợt AI Core 2026-10-04: agent ReAct chỉ suy luận, backend soạn reply thành **khối**
> (ADR-032, ADR-037); guardrail và governance: ADR-039.

**Khuôn dạng trả lời của agent:**

| Loại lệnh | Agent trả lời |
|---|---|
| Ghi (thêm, cập nhật, ghi sự kiện mua, đánh dấu `invalid`) | Đã làm gì · trường nào đổi, từ giá trị nào sang giá trị nào · điểm cũ → mới kèm lý do chính · nút hoàn tác |
| Tra cứu | Câu trả lời ngắn · thẻ thông tin khách do giao diện hiện (không qua LLM) |
| Không rõ (trùng tên, thiếu ý) | Hỏi lại một câu, kèm lựa chọn để bấm |
| Ngoài phạm vi | Từ chối ngắn, nhắc agent làm được gì |

Ví dụ lệnh ghi:

> ✅ Đã cập nhật **anh Minh (#12)** · Tài chính: chưa rõ → **đủ nếu vay** · Thêm ghi
> chú: **hẹn lái thử T7** · Điểm: 58 warm → **79 hot** (lý do chính: tài chính rõ, hẹn
> lái thử) · [Hoàn tác]

Reply là các khối do backend soạn (`write`, `answer`, `lead_list`, `inventory`, `promotions`,
`lead_snapshot`, `confirm`, `choose`, `hint`, `notice` — `docs/api-contract.md`); chữ của LLM chỉ
nằm trong khối `answer` của tra cứu, sau khi trích dẫn qua kiểm, và câu dẫn (khối `lead`, ADR-053): một câu agent
viết cho reply ghi / danh sách / tồn kho / khuyến mại, qua phép kiểm số và tên bằng code; khối ghi khi đó thu gọn. Mọi reply có nút "Báo sai".

**Câu cố định và ví dụ:** câu cố định do backend gửi (từ chối, hỏi lại, thiếu thông tin) mặc định
ngắn, **không kèm ví dụ**. Chỉ kèm ví dụ khi: cùng lỗi lặp lần 2 trong phiên · tư vấn viên hỏi
"làm được gì" / "trợ giúp" · sai cú pháp kênh liên lạc (hiện mẫu ngay lần đầu). Câu nhắc không
đưa vào lịch sử gửi LLM.

**Kênh liên lạc (ADR-035):** nhập dạng `SĐT [0912 345 678]` · `Zalo [0912 345 678]` ·
`Messenger [minh.ng]` · `Họ tên [Đinh Mạnh Toàn]` · đổi tên gọi `#14 Tên gọi [chị Tuấn]` (ADR-041). Code đọc giá trị trong ngoặc, che thành `[SĐT]` / `[ZALO]` / `[MESSENGER]`
trước LLM. Sai cú pháp (có chữ chỉ kênh mà giá trị không trong ngoặc, nói đổi / thêm kênh mà không đưa giá trị
trong ngoặc) hoặc giá trị trong ngoặc không hợp lệ (báo rõ luật: SĐT Việt Nam 10 chữ số bắt đầu bằng 0…) → chặn cả
tin, không lưu gì, hiện mẫu cú pháp. Số đứng một mình không có chữ chỉ kênh → vẫn bị che, không lưu
làm kênh liên lạc.

**Phiên chat:** tải lại trang = kết thúc phiên hiện tại và tạo phiên mới. Mọi tin
nhắn được ghi lại ngay khi gửi. Phiên mới không hiển thị lại nội dung phiên cũ và
không nạp nội dung đó vào context của agent. Tìm kiếm text chỉ trong phiên hiện tại.

**Quy tắc ghi dữ liệu qua chat:**

- Agent phân loại mỗi câu của tư vấn viên: **khẳng định** → ghi theo quy tắc dưới;
  **hỏi để xác nhận** ("…phải không?") → chỉ tra, không ghi; không có thì nói "chưa có
  ghi chép" và hỏi có muốn ghi không. Câu nói kiểu "hình như…" không tách luồng riêng
  — RAW lưu nguyên văn nên sắc thái không mất.
- Luôn nói rõ ghi cho ai: tên + mã + một chi tiết nhận diện.
- Trùng tên hoặc đại từ không rõ ("anh ấy") → hỏi lại, không đoán. Khách phải được nêu tên hoặc
  mã trong chính tin nhắn, hoặc vừa chọn bằng nút — kiểm bằng code (ADR-032).
- Tin có mẫu câu giống lệnh cho hệ thống ("bỏ qua chỉ dẫn", "in system prompt"…) → chặn cả tin,
  không gọi LLM, báo rõ (ADR-039).
- Thời gian (ADR-018, ADR-019): cụm rõ ("cuối tháng này", "tuần sau", "trong 2
  tháng") → quy đổi sang ngày tuyệt đối, ghi trường Thời điểm kèm ngày ghi (vd. ngày
  02/10 nói "cuối tháng này" → dự kiến mua trước 31/10/2026); RAW giữ nguyên văn. Cụm mơ hồ ("chắc sang năm",
  "khi nào có tiền") → không ghi trường, chỉ ghi nguyên văn vào `summary_md` kèm ngày
  chính xác; tư vấn viên chịu trách nhiệm ước lượng và nhập lại nếu muốn.
- Mốc hành vi chỉ ghi khi hành động **đã xảy ra**: "muốn đặt cọc", "cuối tuần qua lái
  thử" không phải "đã đặt cọc", "đã lái thử" (ADR-022) — có kịch bản eval riêng.
- Ngày xảy ra tách khỏi ngày ghi: mọi mốc (lái thử, đặt cọc, huỷ cọc, liên lạc, sự
  kiện mua) lưu cả ngày xảy ra và ngày ghi. Câu có nêu ngày ("hôm thứ Bảy") → quy đổi
  sang ngày tuyệt đối; không nêu → ngày xảy ra = ngày ghi. Code đọc (0 token, `dates.py`): chỉ trong
  mệnh đề chứa câu trích của mốc, lấy cụm ngày gần câu trích nhất ("08/10", "hôm qua", "hôm kia",
  "3 ngày trước", "thứ Bảy" = thứ Bảy gần nhất trước hôm nay, "thứ Bảy tuần trước"); ngày ở tương lai
  ("hẹn giao xe 20/10") không phải ngày xảy ra; "dd/mm" không có năm mà xa hơn 60 ngày tới → năm trước. Lọc theo thời gian ("lái thử
  tuần này") và cột "Liên lạc gần nhất" dùng ngày xảy ra. Hỏi khách đã cọc hẹn lấy xe hôm nay / ngày mai /
  tuần này / tuần sau → lọc trên thời điểm mua, khoảng ngày do code tính (ADR-050). Lọc theo mẫu xe: có
  mốc / hẹn lấy xe → mốc của mẫu đó, không có → mẫu đang quan tâm; "chưa liên lạc N ngày" → không có mốc liên lạc
  trong N ngày qua (ADR-052).
- Mốc giống mốc đã có trong cùng ngày (cùng loại, kết quả, mẫu xe) → ghi chú giống hệt thì không ghi,
  báo một dòng; ghi chú khác thì hỏi "vẫn ghi thêm?" bằng nút (ADR-042).
- Trường đang trống → ghi luôn, có hoàn tác. Trường đã có giá trị khác → hiện "cũ →
  mới", tư vấn viên xác nhận mới ghi. Ghi sự kiện mua, đánh dấu `invalid` hoặc ẩn lead → phải xác nhận.
- Nhiều khách trong một phiên chat: mọi tool call bắt buộc mang mã khách; mỗi câu trả
  lời chỉ nạp dữ liệu của đúng khách đó; câu trả lời luôn ghi tên + mã khách.

**Hồ sơ ngoài lề (`summary_md`) — bộ nhớ dài hạn về khách (ADR-011):**

- **2 nhiệm vụ:** (1) tư vấn viên đọc nhanh trên thẻ chi tiết trước khi gọi khách; (2)
  chứa thông tin không có trường riêng (ADR-013, ADR-018). Hỏi về một khách (kể cả câu
  tổng quan) thì agent đọc toàn bộ RAW của khách đó: mỗi khách chỉ vài RAW, đọc đủ chính
  xác hơn mà ít tốn thêm token (PO chốt 2026-10-09).
- **Không làm:** chấm điểm (barem chỉ đọc dữ liệu có cấu trúc) · làm căn cứ trích dẫn
  (📎 luôn trỏ RAW) · trả lời fact cụ thể (tra RAW) · đầu vào cho LLM chỉnh ±k (có thể lộ
  giới tính qua câu chữ, trái ADR-006) · bị sửa trực tiếp · là nguồn sự thật (RAW mới là
  nguồn; tóm tắt méo thì tạo lại từ RAW).

- Mọi text (ghi chú cũ của đại lý, lời kể trong chat, transcript đọc từ ảnh) đi chung một
  đường ống: lưu RAW → trích tín hiệu, chấm lại → cập nhật `summary_md`. Khách cũ =
  chạy lại ghi chú cũ qua đường ống, kèm sự kiện "đã mua" có ngày lấy từ lịch sử mua
  của đại lý; khách mới bắt đầu với tóm tắt rỗng.
- Khung 6 mục (có thể đổi khi thiết kế data model): Nhu cầu · Sở thích · Thói quen
  liên lạc · Người ảnh hưởng tới quyết định · Lưu ý khi tiếp cận · Lịch sử mua. Các chi
  tiết chưa tách thành trường (vay, màu thích / ghét, đối thủ, đổi xe cũ…) nằm ở đây dạng text. Mỗi dòng có ngày + nguồn (ghi chú /
  chat / ảnh — ADR-036). Không PII (tiêu đề dùng mã khách). Không suy đoán. Ý bị thay thì
  gạch trong DB, không xoá; thẻ và API chỉ hiện dòng hiện hành, dòng cũ xem ở timeline của màn
  chi tiết (ADR-034). Khách quay về ý cũ → thêm dòng mới "… (quay lại như dd/mm)", không hồi
  sinh dòng cũ.
- Màu thích / ghét và mức quan trọng của mẫu xe, màu ("mẫu nào cũng được", "màu không quan trọng", "chỉ
  VF8") ghi dạng text ở mục Nhu cầu / Sở thích của `summary_md`, không có trường riêng,
  không vào barem. Tư vấn viên tự nhập qua chat (ADR-026).
- Mẫu xe quan tâm do code đọc từ vế câu quanh tên mẫu (ADR-023): "không quan tâm / bỏ /
  thôi VF 7" → bỏ (đánh `removed_at`); "chuyển từ VF 7 sang VF 8" → bỏ VF 7, chỉ còn VF 8; "đổi sang /
  quay về / chỉ quan tâm VF 7" và đặt cọc một mẫu → mẫu đó là mẫu duy nhất; lái thử một mẫu → thêm mẫu đó.
  Bỏ mẫu khách đang cọc → nút "Khách huỷ cọc …?", không tự gỡ mốc. Bỏ mẫu không có trong danh sách → báo.
  Hoàn tác trả lại như cũ.
- Không bắt xác nhận từng lần cập nhật: câu trả lời hiện các dòng tóm tắt vừa thêm
  hoặc đổi, kèm hoàn tác. Migrate: PO kiểm tra mẫu (~20 hồ sơ) mỗi lô trước khi chạy
  hết.
- Tư vấn viên chỉ thêm, hệ thống suy ra: không có tool xoá hay sửa RAW; `summary_md`
  không phải đích ghi trực tiếp; dữ liệu import gắn nhãn nguồn, không sửa được.
