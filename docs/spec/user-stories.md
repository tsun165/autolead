# User stories và acceptance criteria

## 5. User stories và acceptance criteria

> **Đã duyệt 2026-10-02; bổ sung đợt AI Core 2026-10-04** (ADR-032 → ADR-039: US-02, 03, 05,
> 12, 13, 14). AC dạng Given / When / Then; (✗) là unhappy path.

**US-01 — Bảng lead ưu tiên.** Là tư vấn viên, tôi muốn xem lead sắp theo điểm, để
biết gọi ai trước.
- Khi mở trang → danh sách thẻ hiện tên, các kênh liên lạc (Zalo, Messenger, SĐT), điểm
  (nút màu theo hạng), mẫu xe quan tâm, thời gian liên lạc gần nhất (không hiện kết quả), mặc định
  sắp điểm giảm dần.
- Khi lọc hạng "hot" → chỉ hiện lead hot. Lọc kết hợp kiểu "hot, quá 7 ngày chưa liên
  lạc" hỏi qua chat (US-08), giao diện không có bộ lọc này (PO chốt 2026-10-02).
- (✗) Lead `invalid` và lead đã ẩn → không hiện trên màn Lead.

**US-02 — Thẻ chi tiết khách.** Là tư vấn viên, tôi muốn biết vì sao khách có điểm
như vậy và đọc nhanh hồ sơ, để tin điểm và chuẩn bị trước khi gọi.
- Khi bấm mũi tên mở rộng của một thẻ → thẻ đó hiện Hồ sơ ngoài lề (`summary_md`) và Vì
  sao nóng (tối đa 5 lý do bằng lời); không có điểm thành phần, không có phiên bản barem;
  không gọi LLM. Hồ sơ ngoài lề chỉ hiện dòng hiện hành; dòng cũ xem ở màn chi tiết (US-13).
- Khi bấm Expand all / Collapse all → mở / đóng phần đó của mọi thẻ cùng lúc.
- Khi bấm 📎 cạnh lý do → hiện đúng câu gốc trong RAW, kèm ngày và nguồn (ghi chú · chat · ảnh;
  ADR-036).
- Khi bấm tên khách hoặc nút "Lịch sử" → mở màn chi tiết khách (US-13).
- Khi bấm nút điểm → mở chat, ô nhập điền sẵn tên + mã khách.
- (✗) Chưa có lý do → hiện "chưa rõ", không có lý do trừ điểm nào được hiện.

**US-03 — Thêm lead qua chat.** Là tư vấn viên, tôi muốn thêm khách mới bằng một câu,
để khỏi điền form.
- Khi gõ "Khách mới chị Lan, SĐT [0912 345 678], hỏi VF6" → tạo lead, mẫu xe quan tâm VF6,
  kênh SĐT, trả lời theo khuôn dạng lệnh ghi, lead hiện trên bảng; LLM chỉ thấy `[SĐT]`.
- Tạo khách **bắt buộc đủ 3** (ADR-035): tên · ít nhất 1 kênh liên lạc đúng cú pháp
  `SĐT [..]` / `Zalo [..]` / `Messenger [..]` · nhu cầu (ít nhất 1 mẫu xe quan tâm hoặc 1 dòng
  tóm tắt mục "Nhu cầu"). Kiểm bằng code, không chỉ dặn trong prompt.
- (✗) Thiếu một trong 3 → **không tạo lead**, không lưu gì; agent nói rõ thiếu gì.
- (✗) Kênh liên lạc sai cú pháp (vd. "zalo 0912…" không có ngoặc) → chặn cả tin trước LLM, không
  lưu gì, hiện ngay mẫu cú pháp.
- (✗) Trùng khách có sẵn (theo SĐT → Zalo / Messenger → tên) → thẻ đối chiếu: tên + mọi kênh
  liên lạc (+ tóm tắt nếu chỉ có tên); nút "Đúng khách này" → ghi vào khách đó và hiện thẻ tổng
  quan mới nhất; "Khách khác" → tạo mới (SĐT trùng thì không cho). Bấm nút không gọi LLM.

**US-04 — Kể thông tin về khách.** Là tư vấn viên, tôi muốn kể lại cuộc nói chuyện
bằng lời tự nhiên, để hồ sơ và điểm tự cập nhật.
- Cho anh Minh (#12) tài chính "chưa rõ"; khi gõ "anh Minh vay được 70%, cuối tháng lấy
  xe" (gõ ngày 02/10) → Tài chính "đủ nếu vay", Thời điểm "dự kiến trước 31/10/2026
  (ghi 02/10)", RAW lưu nguyên văn, chấm
  lại, trả lời hiện cũ → mới và nút hoàn tác.
- (✗) Có hai khách tên Minh → hỏi lại kèm lựa chọn, chưa ghi gì.
- (✗) Trường đã có giá trị khác → hiện cũ → mới, chờ xác nhận.
- (✗) Câu không có tín hiệu → vẫn lưu RAW, báo "không có tín hiệu chấm điểm mới".
- Kể kênh liên lạc mới ("anh Minh đổi Zalo [0988 …]") → kênh trống thì ghi luôn; đã có thì xác
  nhận bằng nút. Ý tóm tắt bị thay → reply hiện "Sở thích: trắng → đỏ", không cần xác nhận.
- Họ tên đầy đủ: `Họ tên [Đinh Mạnh Toàn]` → lưu (PII, không tới LLM). Đổi tên gọi: `#14 Tên gọi [chị Tuấn]` →
  xác nhận bằng nút; thiếu mã khách → không đổi (ADR-041).
- (✗) "anh ấy vừa cọc" (không nêu tên / mã) → hỏi lại khách nào, không lấy khách từ tin trước.

**US-05 — Sự kiện mua, đánh dấu invalid, ẩn lead.** Là tư vấn viên, tôi muốn ghi khách
đã mua hoặc mua hãng khác, và ẩn khách không muốn theo nữa, để lịch sử đầy đủ và bảng
lead gọn.
- Khi gõ "anh Minh nhận xe VF8 rồi" và xác nhận → sự kiện "đã mua VF8" (có ngày), Lịch
  sử mua cập nhật, tín hiệu về "chưa rõ", lead vẫn mở, tag "Đã mua 2026".
- Khi gõ "lead #31 trùng #30" và xác nhận → #31 thành `invalid`, ẩn khỏi bảng mặc định.
- "Xoá hẳn chị Hoa" và xác nhận → **ẩn** chị Hoa khỏi màn hình của tư vấn viên (ADR-020);
  server của nhà cung cấp vẫn lưu đầy đủ, không xoá gì. Agent nói rõ là ẩn, không phải
  xoá.
- Lead đang ẩn có tương tác mới (vd. thêm lead trùng SĐT chị Hoa) → agent báo đây là
  khách đã ẩn, hỏi có hiện lại không; hiện lại thì giữ nguyên lịch sử, chấm lại.
- "Hiện lại chị Hoa" → xác nhận bằng nút → khách quay lại danh sách, giữ toàn bộ lịch sử.
- Mọi xác nhận ở đây là nút trong chat, bấm không gọi lại LLM (ADR-035).

**US-06 — Hoàn tác.** Là tư vấn viên, tôi muốn hoàn tác lệnh ghi vừa rồi, để sửa khi
agent hiểu sai.
- Khi bấm Hoàn tác → các trường về giá trị trước, chấm lại, lịch sử thay đổi ghi lần
  hoàn tác; RAW không bị xoá, ghi chú bị hoàn tác không dùng để chấm.
- (✗) Phiên chưa có lệnh ghi nào → báo không có gì để hoàn tác.

**US-07 — Hỏi về một khách.** Là tư vấn viên, tôi muốn hỏi lại fact và lý do điểm của
một khách, để khỏi lục ghi chú.
- "Anh Minh thích màu gì?" → trả lời kèm trích nguyên văn + ngày từ RAW.
- "Anh Minh hợp màu đỏ phải không?" → chỉ tra, không ghi.
- "Sao anh Minh tụt điểm?" → nêu tín hiệu đã đổi và nguồn, không nêu trọng số.
- "Tại sao quan tâm VF Wild lại thành điểm trừ?" → giải thích quy tắc bằng lời (các mức "thay đổi ưu tiên",
  cao → thấp, kèm một câu lưu ý), không con số (tool `explain_score`, `src/scoring/explain.py`).
- "Sao anh Toàn quan tâm VF Wild lại bị giảm điểm?" (nêu cả khách lẫn yếu tố) → một đoạn ngắn về đúng khách đó:
  đang được tính ở mức nào, thấp hơn mức nào, hạng hiện tại.
- (✗) Không có ghi chép → "chưa có ghi chép", không đoán; hỏi có muốn ghi lại không.

**US-08 — Hỏi xuyên nhiều khách.** Là tư vấn viên, tôi muốn lọc khách bằng câu hỏi, để
nhanh hơn thao tác bảng.
- "Khách nào lái thử tuần này?" → đúng các lead có mốc lái thử trong tuần, mỗi dòng
  có tên + mã.
- "Có bao nhiêu khách đã cọc hẹn tuần này lấy xe?" → đếm và liệt kê khách cọc còn hiệu lực, chưa nhận xe, thời
  điểm mua trong tuần (thứ Hai → Chủ nhật); tiêu đề ghi "dự kiến lấy xe" kèm khoảng ngày. Tương tự hôm nay, ngày
  mai, tuần sau (ADR-050).
- "Có bao nhiêu khách đặt cọc VF 5 tháng này?" → khách có mốc cọc VF 5 trong khoảng đó; "ai đang quan tâm VF 7?"
  → khách có VF 7 trong mẫu quan tâm; "khách hot nào quá 7 ngày chưa liên lạc?" → khách hot không có mốc liên lạc
  trong 7 ngày qua, kể cả chưa từng liên lạc (ADR-052).
- (✗) Không có kết quả → nói rõ là không có.

**US-09 — Migrate toàn bộ khách cũ từ đầu.** *(Hoãn sau MVP — ADR-027.)* Là admin hệ thống (phía hãng; MVP: PO),
tôi muốn toàn bộ dữ liệu khách cũ của đại lý được migrate vào hệ thống trước khi tư vấn
viên bắt đầu dùng, để tư vấn viên làm việc trên dữ liệu đầy đủ. Thêm lead qua chat chỉ
để bổ sung phần bị sót.
- Khi chạy migrate (MVP: script, chạy theo lô trên dữ liệu mock) → số khách trong hệ
  thống khớp số dòng của bảng cũ; mỗi khách có RAW nguyên văn (nguồn import), tín hiệu,
  `summary_md`, điểm; báo cáo tổng chi phí; PII che trước khi gửi LLM.
- Khách có lịch sử mua trong bảng cũ → tạo sự kiện "đã mua" có ngày; ghi chú trước
  ngày mua thuộc chu kỳ cũ, không thành tín hiệu hiện tại.
- (✗) Dừng giữa chừng rồi chạy lại → không tạo trùng.

**US-10 — Phát hành barem mới.** Là admin hệ thống (phía hãng; MVP: PO), tôi muốn
phát hành barem phiên bản mới, để mọi lead được chấm theo luật mới. Chỉ admin xem được
barem; tư vấn viên không có quyền xem.
- Khi đổi file cấu hình barem sang phiên bản mới và chạy script chấm lại (MVP, chưa có
  giao diện admin) → mọi lead (trừ `invalid`) chấm lại, mỗi điểm ghi phiên bản; giao
  diện tư vấn viên không hiện barem hay phiên bản.
- Sau MVP (ADR-038, thiết kế): admin sửa barem trên màn riêng (chỉnh số, thêm tiêu chí), chạy thử
  what-if trên toàn bộ khách, người khác duyệt mới phát hành; quay lui được.

**US-11 — Màn hình Danh mục xe và khuyến mại.** Là tư vấn viên, tôi muốn xem tổng quan
xe còn hàng theo màu, giá từng màu và các chương trình khuyến mại, để tư vấn đúng khi
khách hỏi.
- Khi bấm "Danh mục" ở sidebar → màn hình hai cột toàn màn hình: cột Xe (mỗi mẫu: các
  màu, giá từng màu, số lượng còn; không hiện bảo hành, hậu mãi) · cột Khuyến mại (tên, hiệu lực,
  mẫu xe áp dụng, nội dung gốc).
- Gõ vào ô tìm của một cột → chỉ cột đó lọc theo tên.
- (✗) Màu có số lượng 0 → vẫn hiện, đánh dấu "hết hàng". Khuyến mại hết hạn → không hiện
  mặc định.

**US-12 — Hỏi tồn kho qua chat.** Là tư vấn viên, tôi muốn hỏi nhanh trong chat xe nào
còn màu gì, để trả lời khách ngay khi đang nói chuyện.
- "VF 5 còn màu gì?" → liệt kê từng màu kèm giá và số lượng còn, lấy từ tool tồn kho.
- "VF 5 đỏ còn mấy chiếc?" → đúng số trong DB.
- "Tổng còn bao nhiêu xe?" → tổng theo từng mẫu.
- (✗) Màu số lượng 0 → nói rõ "hết hàng", không bỏ qua. Mẫu không có màu đó → nói mẫu
  không có màu này, khác với hết hàng.
- (✗) Tên mẫu không có trong danh mục → nói không tìm thấy, không đoán.
- "VF 5 đang khuyến mại gì?" / "khuyến mại nào áp cho anh Minh?" → danh sách khuyến mại còn
  hiệu lực theo mẫu xe (hoặc theo mẫu xe khách đang quan tâm), lấy từ tool, không đoán.

**US-13 — Màn chi tiết khách.** Là tư vấn viên, tôi muốn xem toàn bộ một khách và lịch sử
thay đổi, để hiểu khách trước khi gọi và truy lại thông tin cũ.
- Khi bấm tên khách / "Lịch sử" → màn hình nổi đè lên danh sách (danh sách mờ, sidebar chat vẫn
  dùng được): đầu trang (tên, mã, tag, điểm + hạng, kênh liên lạc, mẫu xe, liên lạc gần nhất),
  Vì sao nóng (≤ 5), Hồ sơ ngoài lề (dòng hiện hành), Timeline (mới nhất ở trên).
- Timeline: mỗi mục hiện ngày + nguồn + tiêu đề; câu gốc hiện khi hover; có đổi hạng (không có
  từng lần điểm nhích); "Thích màu trắng (quay lại như 21/05)" khi khách quay về ý cũ.
- Mục đã hoàn tác mặc định ẩn; bật công tắc → hiện mờ + gạch.
- Không sửa trực tiếp; nút "Chat về khách này" điền sẵn `#<mã> ` vào chat. Ghi xong → màn tự tải lại.
- Đóng bằng ✕, Esc hoặc bấm vùng mờ.

**US-14 — Báo agent sai.** Là tư vấn viên, tôi muốn báo một câu trả lời sai, để đội sửa agent.
- Khi bấm "Báo sai" trên một reply (lý do tuỳ chọn) → lượt đó được đánh dấu cho PO rà, thành
  case eval (ADR-039); reply hiện "đã ghi nhận".
