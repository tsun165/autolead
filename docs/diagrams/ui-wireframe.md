# Wireframe tạm — giao diện tư vấn viên

> PO chốt hướng 2026-10-02; chi tiết còn chỉnh khi xem bản chạy. Căn cứ: US-01 → US-08,
> US-11, US-12 (`docs/spec/user-stories.md`), `docs/spec/chat.md`, `docs/spec/scope.md`.
> Stack: React + Vite + Tailwind ở `frontend/` (`ARCHITECTURE.md`). Hai màn hình: Lead
> (mục 1) và Danh mục (mục 3); sidebar chat (mục 2) dùng chung cho cả hai.

## 0. Phong cách (PO chốt 2026-10-02)

- **Cảm giác chung:** nền trắng / xám rất nhạt, thẻ
  bo góc, đổ bóng nhẹ, tiêu đề + dòng phụ. **Không** lấy bố cục lưới, panel nổi, gradient.
- **Màu (bắt buộc):** chỉ hai màu chủ đạo — trắng `#FFFFFF` và xanh `#006AF5`. Không
  dùng gradient. Xanh cho: sidebar hẹp (nền đặc), nút chính, mục đang chọn, link, bong bóng
  và đầu khung chat. Viền, chữ phụ, tag hạng hot/warm/cold dùng xám và pastel nhạt của skill.
- **Chế độ tối (PO chốt 2026-10-05):** chỉ đảo trắng ↔ đen — nền trắng thành đen, chữ đen thành
  trắng; nền phụ, viền, chữ phụ xám đảo theo (xám nhạt ↔ xám đậm) để vẫn đọc được. **Giữ nguyên**
  xanh `#006AF5` (sidebar, nút, bong bóng chat), chữ trắng trên nền xanh, pastel hạng
  hot / warm / cold. Không thêm màu mới. Mặc định chế độ sáng; nhớ lựa chọn cho lần mở sau trên
  cùng máy. Áp cho mọi màn, kể cả màn đăng nhập và `/privacy`.
- **Khổ màn hình (PO chốt 2026-10-05):** chỉ làm cho web, rộng từ 1024px trở lên; không làm
  tablet, điện thoại. Bố cục giữ nguyên ở mọi khổ (thanh điều hướng dọc trái, chat đẩy nội dung,
  Danh mục 2 cột cạnh nhau để nhìn tổng thể). Chỉ sửa chỗ bị khuất: khi vùng nội dung hẹp (vd. chat
  đang mở), thanh trên màn Lead co ô tìm lại rồi cho lọc hạng + Expand all xuống dòng, không cuộn
  ngầm — mọi nút luôn nhìn thấy.
- **Skill UI:** màn ứng dụng theo file này. Landing (mục 10) có thể dùng skill
  `design-taste-frontend` (`.agents/skills/`); khi skill mâu thuẫn với file này, **file này thắng**.
- **Chat:** một nút chat duy nhất, cố định ở góc trên phải màn hình, bật / tắt sidebar chat
  bên phải; mặc định mở sẵn (mục 2).
- **Chữ:** một font hỗ trợ đủ dấu tiếng Việt (gợi ý Be Vietnam Pro qua Google Fonts) cho cả
  tiêu đề và nội dung; không dùng serif của skill (máy không có sẽ rơi về Times).
- **Icon:** không emoji, dùng icon.
- **Mọi ô tìm kiếm** (Lead, Danh mục, chat): lọc ngay khi gõ, không phân biệt hoa thường,
  bỏ qua dấu tiếng Việt khi so khớp, xoá chữ thì hiện lại đủ.
- Không lấy từ ảnh: avatar (thẻ lead không có avatar), cờ quốc gia.

## 1. Màn hình Lead (PO chốt lần 3, 2026-10-02)

- **Sidebar trái thu hẹp = thanh điều hướng:** rộng 64–72px, nền `#006AF5`. Logo ở trên ·
  2 icon điều hướng Lead, Danh mục (mục 3), mục đang chọn nổi rõ · **nút đổi giao diện sáng /
  tối ngay trên avatar** (bấm là đổi; icon theo giao diện hiện tại: sáng → mặt trăng, tối → mặt
  trời) · avatar tư vấn viên ở
  dưới; bấm avatar mở menu nhỏ: email đang đăng nhập + nút Đăng xuất (ADR-031). Trước app là
  màn đăng nhập, trước đó là landing (mục 10). Không có lọc nhanh.
- **Màn đăng nhập (PO chốt 11/10, ADR-031):** không hiện email / mật khẩu. Một nút **[Dùng thử bản demo]**
  đăng nhập tài khoản demo chung, dòng nhỏ "Tài khoản demo dùng chung — dữ liệu khách là mock", link "← Về trang
  giới thiệu". Bản build không có tài khoản demo (`VITE_LOGIN_EMAIL` trống) thì hiện form email + mật khẩu trống.
- **Thanh trên:** tiêu đề · ô tìm kiếm · lọc hạng hot / warm / cold (mỗi hạng có số lượng,
  mục đang chọn nổi rõ, bấm lại để bỏ) · nút **Expand all / Collapse all**. Chừa chỗ trống
  ở góc phải cho nút chat (nút chat không thuộc thanh trên, xem mục 2). Không có lọc "quá N ngày chưa liên lạc", "đã ẩn", `invalid` — lọc kiểu đó hỏi qua
  chat (US-08). Lead `invalid` và lead đã ẩn không hiện trên màn này.
- **Ô tìm màn Lead:** lọc danh sách thẻ theo tên hoặc mã khách (gõ "12" hay "#12" đều ra
  #12); kết hợp với lọc hạng đang chọn (thoả cả hai). Không ra kết quả → "Không tìm thấy
  khách nào". Số đếm trên nút lọc hạng không đổi theo ô tìm.
- **Danh sách:** **một cột duy nhất** các thẻ lead nằm ngang, xếp chồng từ trên xuống; chỉ
  cuộn dọc, không thẻ xếp ngang, không cuộn ngang. Mặc định sắp điểm giảm dần.
- **Thẻ lead** (bố cục ở mục 1b), không avatar, không popup:
  - Hàng 1 (luôn hiện), 4 ô: **Tên** (+ mã, tag "Đã mua MM/YYYY" nếu có) · **Liên lạc**
    (hiện hết các kênh có, theo thứ tự Zalo → Messenger → SĐT; kênh không có thì bỏ dòng) ·
    **Xe + thời gian**: mẫu xe quan tâm ở trên, thời gian liên lạc gần nhất ở dưới (chỉ thời
    gian, không nhãn, không kết quả như "nghe máy") · **Lead Score** (nút bo tròn, màu theo
    hạng, số bên trong là điểm chính xác) và **nút mũi tên mở rộng nằm ngay bên dưới nút
    Lead Score**, trong cùng ô.
  - Hàng 2 (mở rộng, mặc định thu gọn), 2 ô: **Hồ sơ ngoài lề** (`summary_md`, render
    Markdown) · **Vì sao nóng** (tối đa 5 lý do bằng lời, mỗi lý do có icon kẹp giấy). Tên khách và nút
    "Lịch sử" mở màn chi tiết khách (mục 6).
- **Thao tác:**
  - Mũi tên dưới nút Lead Score → mở / đóng hàng 2 của **riêng thẻ đó**.
  - Expand all / Collapse all → mở / đóng hàng 2 của **mọi thẻ** cùng lúc; sau đó vẫn
    mở / đóng từng thẻ bằng tay được.
  - Bấm nút Lead Score → mở sidebar chat (mục 2), ô nhập điền sẵn "tên (#mã) ".
  - Icon kẹp giấy cạnh lý do → hiện câu gốc trong RAW kèm ngày và nguồn.
- **Trợ lý AI:** sidebar chat bên phải, xem mục 2.

```mermaid
flowchart LR
  subgraph SIDE["Sidebar hẹp, nền #006AF5"]
    direction TB
    LOGO["Logo"]
    NAV["[Lead] (đang chọn) · [Danh mục]"]
    THEME["Nút sáng / tối"]
    ME["Tư vấn viên"]
    LOGO --- NAV --- THEME --- ME
  end
  subgraph MAIN["Vùng nội dung — một cột, chỉ cuộn dọc"]
    direction TB
    TOP["Tiêu đề · ô tìm · lọc hạng · [Expand all / Collapse all]"]
    C1["Thẻ thu gọn: chỉ hàng 1"]
    C2["Thẻ đang mở: hàng 1 + hàng 2"]
    C3["Thẻ thu gọn ..."]
    TOP --> C1 --> C2 --> C3
  end
  CHAT["Sidebar chat bên phải — vùng nội dung co lại"]
  C1 -- "mũi tên" --> C2
  C1 -- "bấm nút Lead Score" --> CHAT
```

### 1b. Bố cục một thẻ lead

Không hiện điểm từng lý do, trọng số, breakdown, phiên bản barem. Không có các phần: đang
vướng, tín hiệu, xe & khuyến mại, lịch sử, kết quả liên lạc (PO bỏ 2026-10-02).

```text
┌──────────────────┬──────────────────────┬──────────────┬────────────────────┐
│ Anh Minh  #12    │ Zalo: 0901 234 123   │ VF8 Plus     │      ( 79 )        │  hàng 1
│ [Đã mua 08/2026] │ Messenger: minh.ng   │ 2 ngày trước │    nút màu HOT     │
│                  │ SĐT: 0901 234 123    │              │       [v]          │
├──────────────────┴──────────────────────┼──────────────┴────────────────────┤
│ HỒ SƠ NGOÀI LỀ                          │ VÌ SAO NÓNG                       │  hàng 2
│ Nhu cầu: xe gia đình 7 chỗ…             │ Đã lái thử              [kẹp] 28/09│  (mở rộng)
│ Sở thích: màu trắng, nội thất…          │ Đủ tài chính nếu vay    [kẹp] 30/09│
│ Thói quen liên lạc: …  (6 mục)          │ Dự định mua trong 1 tháng [kẹp] 01/10│
└─────────────────────────────────────────┴───────────────────────────────────┘
```

- **Màu nút Lead Score** theo hạng API trả về (`tier`), không tự tính ngưỡng ở giao diện:
  hot đỏ cam · warm vàng · cold xám xanh. Có `title` / `aria-label` "79 điểm · hạng hot"
  vì hạng chỉ thể hiện bằng màu.
- `[v]` = mũi tên mở rộng, ngay dưới nút Lead Score, căn giữa theo nút; xoay lên khi đang mở.
- Ô Xe + thời gian: nhiều mẫu xe → nối bằng dấu phẩy, dài thì xuống dòng. Chưa có mẫu
  → "chưa rõ". Thời gian dạng tương đối ("2 ngày trước"); chưa liên lạc lần nào → "—".
- Hai ô hàng 2 rộng bằng nhau. Chưa có lý do → "chưa rõ". `summary_md` rỗng → "Chưa có
  ghi chép".
- Khi sidebar chat mở và thẻ hẹp lại: các ô giữ nguyên thứ tự, chữ được xuống dòng; không
  cắt mất tên, điểm.

## 2. Sidebar chat bên phải (dùng chung cả hai màn hình)

- **Nút chat:** chỉ một nút (icon bong bóng chat), đặt `position: fixed` ở **góc trên bên
  phải màn hình**, cùng một vị trí trên cả hai màn hình và **đứng yên khi chat mở hay
  đóng** — không trượt theo vùng nội dung, không có bản sao trong thanh trên.
  - Đóng: nền `#006AF5`, icon trắng. Mở: nền trắng, viền và icon `#006AF5` (nổi trên đầu
    khung chat màu xanh). Đổi màu bằng transition khoảng 200–300ms; hover đậm hơn một chút.
  - Đây là **cách duy nhất** để đóng / mở chat: đầu khung chat **không có nút X / đóng**
    (nút X của ô tìm trong chat vẫn giữ). Đầu khung chat chừa chỗ bên phải cho nút này.
- Bấm → sidebar phải đẩy ra (khoảng 360–400px) chứa chatbot; vùng nội dung **co lại**
  nhường chỗ, không đè, không overlay. Bấm lại → đóng, vùng nội dung giãn ra.
- **Dải xanh đầu khung chat cao bằng thanh trên** của màn hình (cùng một chiều cao cố định,
  không tính theo padding), mép dưới hai bên thẳng hàng thành một đường ngang liền.
- Mặc định mở sẵn khi vào trang.
- **Tìm trong chat** (scope: Must): icon kính lúp ở đầu khung chat → hiện ô tìm. Gõ thì tô
  sáng các tin khớp, hiện vị trí / số kết quả ("2/5"), nút lên / xuống nhảy giữa các tin và
  cuộn tới tin đó. Esc hoặc nút X → đóng ô tìm, bỏ tô sáng. Không phân biệt hoa thường, bỏ
  qua dấu tiếng Việt khi so khớp. Không ra kết quả → "0 kết quả". Chỉ tìm trong phiên hiện
  tại, làm hoàn toàn trên giao diện, không gọi LLM, không gọi API.
- Nội dung tin nhắn: xuống dòng thật; Markdown (in đậm…) được render, không hiện ký tự `**`.
- Khi hẹp, thẻ lead vẫn phải đọc được tên, điểm, hạng; thông tin phụ được xuống dòng.

```mermaid
flowchart TB
  subgraph CHATBOX["Sidebar chat bên phải (bật / tắt bằng nút chat cố định góc trên phải)"]
    direction TB
    MSG_USER["Tin của tư vấn viên: 'anh Minh vay được 70%, cuối tháng lấy xe'"]
    MSG_WRITE["Trả lời lệnh ghi: [icon check] Đã cập nhật anh Minh (#12)<br/>Tài chính: chưa rõ → đủ nếu vay · Điểm 58 warm → 79 hot<br/>[Hoàn tác]"]
    MSG_ASK["Trả lời khi không rõ: 'Có 2 khách tên Minh' → [Minh #12 · VF6] [Minh #40 · VF3]"]
    MSG_CONFIRM["Cần xác nhận (cũ → mới, đã mua, invalid, ẩn): [Xác nhận] [Huỷ]"]
    MSG_STOCK["Hỏi tồn kho (US-12): 'VF 5 còn màu gì?' →<br/>Đỏ 537tr · còn 3 · Xanh 529tr · còn 1 · Trắng 529tr · hết hàng"]
    INPUT["Ô nhập + nút gửi"]
    MSG_USER --> MSG_WRITE --> MSG_ASK --> MSG_CONFIRM --> MSG_STOCK --> INPUT
  end
```

Tải lại trang = phiên chat mới: khung chat trống hoàn toàn, không lời chào, không hiện lại nội
dung cũ. Có tin nhắn mới (hoặc đang chờ trợ lý trả lời, hoặc vừa mở lại chat) thì tự cuộn xuống
tin mới nhất.

MVP chỉ làm giao diện web desktop; chưa thiết kế layout mobile.

## 3. Màn hình Danh mục (US-11, ADR-025)

Mở từ icon "Danh mục" ở sidebar. Hai cột **song song** (trái: Xe, phải: Khuyến mại) chia
đôi vùng nội dung, mỗi cột cuộn dọc riêng và có **thanh tìm kiếm riêng** ở đầu cột — tìm ở
cột nào chỉ lọc cột đó; thanh tìm dính ở đầu cột khi cuộn; không ra kết quả → "Không tìm
thấy" trong cột đó. Mở sidebar chat thì hai cột cùng co lại, vẫn song song.

```mermaid
flowchart LR
  SIDE["Sidebar: Logo · [Lead] · [Danh mục] · Tư vấn viên"]
  subgraph CARS["Cột Xe"]
    direction TB
    SC["Ô tìm tên xe"]
    CAR1["Thẻ mẫu xe: tên · giá từ (không hiện bảo hành, hậu mãi)<br/>Bảng màu: chấm màu · tên màu · giá · số lượng còn<br/>Số lượng 0 → tag 'hết hàng'"]
    SC --> CAR1
  end
  subgraph PROMOS["Cột Khuyến mại"]
    direction TB
    SP["Ô tìm tên khuyến mại"]
    PR1["Thẻ khuyến mại: tên · hiệu lực từ–đến · mẫu xe áp dụng (tag)<br/>Nội dung gốc (thu gọn được)"]
    SP --> PR1
  end
  SIDE --> CARS
  SIDE --> PROMOS
```

Khuyến mại hết hạn ẩn mặc định. Không có thao tác ghi trên màn hình này (chỉ xem).

## 4. Dữ liệu mock để thử giao diện

Mock bám hình dạng trong `docs/api-contract.md` (`GET /api/v1/inventory` đã chạy thật). Cần đủ:

- Đủ 3 hạng hot / warm / cold · 1 lead đủ 3 lý do · 1 lead chưa có lý do và `summary_md`
  rỗng · 1 lead có đủ Zalo, Messenger, SĐT · 1 lead chỉ có SĐT · 1 lead có tag "Đã mua
  MM/YYYY" · ít nhất 8 lead để thử Expand all / Collapse all và cuộn.
- 4 mẫu xe, có màu khác giá trên cùng một mẫu, ít nhất 1 màu hết hàng (số lượng 0).
- Khuyến mại: ít nhất 1 còn hiệu lực, 1 đã hết hạn (ẩn mặc định).
- Chat: ít nhất 8 tin, đủ các kiểu ở mục 2, để thử tìm trong chat.

## 5. Kiểm tra trước khi coi là xong

Ở 1024px, 1280px, 1366px và 1440px: màn Lead (chat mở và đóng; có thẻ đang mở; thử Expand all rồi đóng
riêng một thẻ; thử tìm trong chat; bấm nút Lead Score mở chat) ·
màn Danh mục (chat mở và đóng, thử tìm ở từng cột) · màn chi tiết khách (mở từ thẻ và từ chat;
  danh sách mờ, chat vẫn dùng được; lọc timeline; công tắc hoàn tác; Esc đóng) · chat: đủ các loại
  khối ở mục 7, bấm nút xác nhận / chọn khách, lỗi + Thử lại, thẻ được làm mới và highlight. Không chỗ nào hiện điểm từng lý do,
trọng số, breakdown, phiên bản barem.
Chế độ tối: đi lại các màn trên ở cả hai chế độ — bấm nút đổi ngay, icon đổi theo, không còn ô
nền trắng hay chữ đen sót lại, chữ đọc rõ; tải lại trang vẫn giữ chế độ đã chọn.

## 6. Màn chi tiết khách (US-13, ADR-034) — đợt AI Core

Mở khi bấm tên khách hoặc nút "Lịch sử" (góc dưới bên phải ô Vì sao nóng, khi thẻ mở rộng), hoặc bấm một dòng trong khối `lead_list` của
chat. **Màn hình nổi đè lên danh sách** (overlay, rộng ~70% vùng nội dung, cao gần toàn màn,
bo góc, đổ bóng); phần danh sách phía dưới **làm mờ** (`backdrop-filter: blur`) và không bấm được.
**Sidebar chat giữ nguyên, nét, dùng được** khi overlay mở. Đóng: nút ✕ góc trên phải overlay, Esc,
hoặc bấm vùng mờ. Không có thao tác ghi.

```text
┌─ Anh Minh  #12  [Đã mua 08/2026]                              ( 79 ) HOT    ✕ ┐
│ SĐT 0901 234 123 · Zalo 0901 234 123 · Messenger minh.ng                        │
│ Quan tâm: VF 8, VF 6 · Liên lạc gần nhất: 2 ngày trước      [Chat về khách này] │
├────────────────────────────────────┬────────────────────────────────────────────┤
│ VÌ SAO NÓNG (≤ 5)                  │ HỒ SƠ NGOÀI LỀ (dòng hiện hành)            │
│ Đã lái thử              📎 28/09   │ ## Nhu cầu …                               │
│ Đủ tài chính nếu vay    📎 30/09   │ ## Sở thích …                              │
├────────────────────────────────────┴────────────────────────────────────────────┤
│ TIMELINE  Lọc: [Tất cả][Ghi chú][Mốc][Thay đổi][Hạng]   ( ) Hiện mục đã hoàn tác │
│ 04/10 · chat     Sở thích: Thích màu đỏ → Thích màu trắng (quay lại như 21/05)   │
│ 01/10 · chat     Sở thích: Thích màu trắng → Thích màu đỏ                        │
│ 28/09 · chat     Hạng: warm → hot (Đã lái thử)                                   │
│ 28/09 · chat     Mốc: đã lái thử VF 8                                            │
│ 23/09 · ghi chú  Tài chính: chưa rõ → đủ nếu vay                                 │
│ 21/05 · ảnh      Ghi chú mới                                                     │
└──────────────────────────────────────────────────────────────────────────────────┘
```

- Dữ liệu: `GET /leads/{id}` (đầu trang, lý do, tóm tắt) + `GET /leads/{id}/timeline`.
- Timeline **mới nhất ở trên, cũ nhất ở dưới** (PO đổi 04/10); mở overlay thì ở đầu danh sách. Mỗi dòng: ngày
  (dd/mm, thêm năm nếu khác năm nay) · nhãn nguồn (ghi chú / chat / ảnh) · `title`. **Hover** dòng
  có `quote` → tooltip câu gốc. Bộ lọc theo `kind`: Ghi chú = `note`; Mốc = `milestone`; Thay đổi =
  `field`, `contact`, `summary`, `visibility`; Hạng = `tier`.
- Công tắc "Hiện mục đã hoàn tác" mặc định tắt; bật → các mục `undone` hiện mờ + gạch ngang.
- "Chat về khách này" → mở sidebar chat (nếu đang đóng), điền `#12 ` vào ô nhập, focus ô nhập.
- Chat ghi xong cho khách đang mở (`lead_ids` chứa id) → overlay tự tải lại hai API trên.
- Khách đang ẩn → đầu trang có tag xám "Đang ẩn".

## 7. Khối trong chat (ADR-037) — đợt AI Core

Giao diện render `reply.blocks` theo thứ tự (hình dạng: `docs/api-contract.md`); không render
`reply.text`. Gửi tin bằng `POST …/messages/stream` (SSE), body có `client_msg_id` (UUID sinh ở
giao diện, giữ nguyên khi bấm "Thử lại").

- **Đang chờ:** dưới tin của tư vấn viên hiện dòng status mới nhất (event `status`, chữ xám, có
  chấm động) — thay bằng các khối khi event `reply` tới.
- **`lead` (ADR-053):** câu dẫn chữ thường cỡ thân (14px), đứng đầu reply, không viền. Có khối này thì: `write` thu gọn
  thành dòng tên (#mã) + chip điểm `58 warm → 79 hot` + "N trường đổi", nút **Chi tiết** (mở / gập) hiện lại đủ
  các dòng như dưới; Hoàn tác, Báo sai giữ nguyên. `lead_list` / `inventory` / `promotions`: tiêu đề cũ thành dòng phụ
  nhỏ xám dưới câu dẫn. Không có khối `lead`: mọi khối hiện như dưới.
- **`write`:** thẻ có viền trái màu xanh `#006AF5`; dòng đầu `title` + **tên (#mã)** (bấm → màn
  chi tiết); mỗi `changes[i]` một dòng `label: old → new` (old xám gạch, new đậm; `old` rỗng thì
  chỉ hiện new); dòng điểm `58 warm → 79 hot` (màu hạng) + "lý do chính: …"; phần tóm tắt: "+ dòng"
  và "cũ → mới". Nút **Hoàn tác** khi `can_undo`; bấm xong chỉ thay nút bằng nhãn "Đã hoàn tác",
  không hiện thêm tin trả lời.
- **`answer`:** Markdown; mỗi trích dẫn là chip 📎 nhỏ, hover → câu gốc + ngày + nguồn.
- **`lead_list`:** danh sách gọn, mỗi dòng: chấm màu hạng · nhãn; bấm → màn chi tiết.
- **`inventory`:** bảng nhỏ: chấm màu (hex) · tên màu · giá (triệu) · "còn N" / tag "hết hàng".
- **`promotions`:** mỗi khuyến mại: tên, hiệu lực, tag mẫu xe; nội dung thu gọn được.
- **`lead_snapshot`:** thẻ tổng quan thu nhỏ (như thẻ lead đang mở rộng) của khách vừa xác nhận.
- **`confirm`:** `title`, các dòng `label: old → new`, hàng nút theo `buttons` (`style`: `primary`
  xanh / `secondary` viền / `danger` đỏ). Bấm → `POST …/actions/{action_id}` `{choice}`; trong lúc
  chờ, nút quay; xong thì **kết quả thay khối xác nhận ngay trong cùng tin nhắn** (Đồng ý → khối
  "Đã cập nhật…"; Huỷ → "Đã huỷ, giữ nguyên như cũ"), không thêm tin nhắn mới. Khối "Đã cập
  nhật…" của nút cùng khách với khối `write` đã có trong tin thì **gộp thành một khối** (tóm tắt, các dòng đổi, điểm),
  không hiện hai khối lặp tóm tắt.
- **`choose`:** mỗi lựa chọn là một thẻ nhỏ: tên + mã, mọi kênh liên lạc, tóm tắt thu gọn (nếu có),
  tag "Đang ẩn" nếu `hidden`; nút theo `buttons` của lựa chọn đó. Bấm như `confirm`.
- **`hint`:** chữ nhỏ xám có icon ℹ (vd. mẫu cú pháp kênh liên lạc).
- **`notice`:** `info` xám · `warn` vàng · `error` đỏ nhạt.
- **Lỗi** (event `error` hoặc HTTP lỗi): khối đỏ nhạt "message" + nút **Thử lại** (gửi lại đúng
  text và `client_msg_id`).
- `degraded` → dòng nhỏ "Trợ lý đang chạy chế độ dự phòng" dưới reply.
- Stream SSE đứt giữa chừng → tự gọi `POST …/messages` cùng `client_msg_id` (không hỏi người dùng).
- Thẻ có `pending_processing` → tag nhỏ xám "chờ xử lý".
- Mỗi reply của agent có icon cờ nhỏ **"Báo sai"** (hiện khi hover reply) → popover ô lý do tuỳ chọn
  + nút Gửi → `POST /chat/messages/{message_id}/report` → icon chuyển "đã báo".
- Sau mỗi reply có `lead_ids`: gọi lại `GET /leads/{id}` cho từng id, cập nhật thẻ trong danh sách
  và **highlight** thẻ đó ~2 giây (nền xanh nhạt mờ dần); khách bị ẩn / `invalid` thì bỏ khỏi danh
  sách; overlay chi tiết đang mở thì tải lại. Sau Hoàn tác / bấm nút cũng làm như vậy.
- **Ô nhập:** placeholder "Kể về khách… Kênh liên lạc: SĐT [0912 345 678] · Zalo [..] · Messenger [..]".
  Enter gửi, Shift+Enter xuống dòng; khoá gửi khi đang chờ reply (tránh gửi dồn). Ô tự giãn chiều cao theo
  nội dung (tối đa ~6 dòng, quá thì cuộn bên trong); ô trống chỉ cao một dòng.
- **Nút "+"** bên trái ô nhập (ADR-043) → menu nhỏ hai mục: "Bảng tính" (mở modal mục 9) · "Ảnh" (VLM, Could —
  ⚠️ hành vi chờ PO chốt).

## 8. Trang `/privacy` (ADR-039)

Link nhỏ "Quyền riêng tư" ở cuối sidebar trái. Trang tĩnh, **viết như khi triển khai thật**, ngắn,
nói đúng cơ chế đang chạy: căn cứ (Luật Bảo vệ dữ liệu cá nhân 2025); bên chịu trách nhiệm (đại lý là bên kiểm soát
dữ liệu); dữ liệu và mục đích (không lưu tuổi, thu nhập, bản mệnh, khoảng cách); sự đồng ý; AI xử lý thế nào (che SĐT,
email, CCCD, biển số, kênh trước khi gửi LLM; `gpt-oss-120b`, `DeepSeek-V4-Flash` qua FPT AI Factory; AI chỉ đề xuất);
lưu ở đâu, bao lâu (Supabase, máy chủ ở Singapore, Langfuse; một số máy chủ ngoài Việt Nam; log agent 90 ngày, trace
30 ngày); quyền của khách ("xoá" trên app là ẩn, xoá hẳn do đại lý làm); khi có sự cố. **Dòng cuối**, chữ nhỏ, có gạch
ngăn: bản hiện tại là bản demo của đội Softmax (P-102) chạy trên dữ liệu mock; đội không chịu trách nhiệm về lộ, lọt dữ
liệu thật nhập vào bản demo hoặc phát sinh khi triển khai sau này. Không nêu tên cá nhân (PO sửa 15/10).

## 9. Modal nạp bảng tính (ADR-045)

Mở từ nút "+" → "Bảng tính". Modal giữa màn hình (rộng ~800px), 4 bước trên một modal, không chuyển trang:

1. **Chọn file:** vùng kéo thả + nút "Chọn file" (`.xlsx`, `.csv`, ≤ 1 MB, ≤ 200 dòng). Không có "file mẫu": file
   bẩn thế nào hệ thống cũng tự phân tích (ADR-045). Chọn xong → `POST /imports` → spinner "Đang phân tích file…".
   Lỗi (`no_header`, `file_unsupported`…) hiện một dòng đỏ.
2. **Câu hỏi** — chỉ hiện khi `questions` không rỗng; không có câu hỏi thì đi thẳng bước 3. Đầu bước một dòng tóm tắt
   những gì hệ thống đã tự xử lý ("Đã tìm tiêu đề ở dòng 5 · chuẩn hoá 2 SĐT · đổi 3 ngày · tách cột Zalo /
   Facebook"). Mỗi câu hỏi một thẻ: câu + các nút (vd. "Cột “Biển số xe cũ” không khớp trường nào. [Đưa vào ghi chú]
   [Bỏ qua]"; "File này đã nạp ngày 09/10 (10 khách). [Vẫn nạp] [Huỷ]"; "Dòng 6 — Trần Thị Bình (SĐT ···002) trùng SĐT
   với Chị Bình (#4330). [Gộp ghi chú vào khách này] [Bỏ qua]"). Bấm nút → `PUT /imports/{id}` với `answers`,
   thẻ thu gọn thành câu trả lời. Link nhỏ "Xem ghép cột" mở bảng đầy đủ: "Cột trong file" → dropdown "Trường
   AutoLead" (hai lựa chọn cuối "Đưa vào ghi chú" · "Bỏ qua"); đổi dropdown → `PUT /imports/{id}` với `mapping`.
   Từ điển mặc định "Bỏ qua" cho STT, giá niêm yết, thông tin TVV; cột "Zalo / Facebook" hiện "Zalo / Messenger (tự
   tách)": số điện thoại → Zalo, link `fb.com` / `m.me` → Messenger.
3. **Xem trước:** mỗi dòng một hàng: số dòng · tên · kênh (3 số cuối) · mẫu xe · trạng thái
   (`ok` xanh · `merge` xanh dương "Gộp vào #4330" · `duplicate` vàng "Trùng SĐT — bỏ qua" · `invalid` đỏ kèm lý do) · cảnh báo (icon, hover xem). Đầu
   bảng: "9 dòng sẽ nạp · 1 trùng · 0 lỗi". Nút **[Nạp 9 khách]** (khoá khi 0 dòng `ok`) · [Huỷ].
4. **Đang nạp / xong:** thanh tiến độ "Đã nạp 4/9" (hỏi `GET /imports/{id}` mỗi 1 giây; đóng modal vẫn chạy nền).
   Lô `failed` (vd. server khởi động lại): "Đã nạp 4/10 — [Nạp tiếp]" (gọi lại `commit`, chỉ chạy dòng chưa xong).
   Xong: mỗi dòng có tên khách (link mở màn chi tiết) + điểm và hạng mới; dòng `failed` hiện lý do. Nút
   **[Hoàn tác cả lô]** · [Đóng]. Đóng → làm mới danh sách lead, highlight các thẻ vừa thêm như sau reply chat,
   và khung chat có thêm **một tin tóm tắt** (không gọi LLM): "Đã nạp 10 khách từ `import_khach_10.xlsx`: 3 hot ·
   4 warm · 3 cold" + nút [Hoàn tác cả lô].

## 10. Landing page (ADR-044)

Trang giới thiệu, hiện khi **chưa đăng nhập**; đã có phiên thì vào thẳng app. Không thêm URL mới: landing →
nút **[Dùng thử]** → màn đăng nhập (nút [Dùng thử bản demo], mục 1) → app. Khi tắt đăng nhập (dev local)
landing vẫn hiện, [Dùng thử] vào thẳng app và nhớ trong tab đang mở. Theo mục 0: trắng + `#006AF5`, không
gradient, có nút sáng / tối, khổ web ≥ 1024px. Logo: monogram A L (`presentation/logo/brandkit_generated/`, PO
chốt 15/10) ở header landing, màn đăng nhập, favicon; trên sidebar xanh đặt trong ô trắng bo góc (chữ A cùng màu nền).

Nội dung tối giản (PO chốt 09/10, đổi câu chữ 13/10 — PR #110, sửa 14/10 cho đúng sản phẩm): một màn hero, một hàng
3 giá trị cốt lõi, không có phần "Cách dùng" hay dải dữ liệu.

- **Thanh trên:** logo + "AutoLead" · nút sáng / tối.
- **Hero (2 cột 7/12 – 5/12):** trái — tiêu đề 2 dòng "AutoLead: Chấm điểm" / "và Quản trị Lead" (chữ "AutoLead" màu
  nhấn), câu mô tả "Theo dõi và tối ưu công việc qua một khung chat. Tri thức chấm điểm lấy từ hãng xe, mỗi lý do đều
  có minh chứng.", nút [Dùng thử] (to, nổi bật), dòng nhỏ "Bản demo — dữ liệu khách là mock · Không cần tạo tài
  khoản.". Phải — **thẻ lead mẫu** dựng bằng HTML (không dùng ảnh chụp, tự đổi theo sáng / tối): Anh Minh #12, VF 8,
  nút điểm hot **77**; 2 lý do có kẹp giấy kèm câu gốc ("Đã lái thử" — "Anh Minh lái thử VF 8 sáng nay, ưng lắm";
  "Dự định mua trong 7 ngày tới" — "Anh Minh gọi lại, chốt lấy xe ngày 18/10"), một dòng "+ 3 lý do khác: đủ tài chính
  nếu vay · tự quyết định việc mua · đã chọn được một mẫu xe". Lý do chỉ dùng câu có trong `src/scoring/reasons.py`;
  77 là điểm barem v0 của đúng 5 tín hiệu này (25 + 20 + 12 + 10 + 10). Đổi barem thì tính lại.
- **3 giá trị cốt lõi (một hàng, 3 cột; biểu tượng + tiêu đề + một đoạn):**
  1. *Quản trị khách cùng tri thức hãng*: Toàn bộ khách trong một danh sách, xếp ưu tiên theo barem của hãng (bản
     demo dùng barem mẫu), mỗi lý do kèm minh chứng.
  2. *Tương tác hệ thống xu thế mới*: Giao tiếp với hệ thống bằng ngôn ngữ tự nhiên qua khung chat. Agent bóc tách,
     nạp vào cơ sở dữ liệu có cấu trúc một cách tự động.
  3. *Bảo toàn trí nhớ dài hạn*: Lịch sử dữ liệu được bảo toàn qua đánh mốc thời gian. Thao tác tra cứu thông tin dễ
     dàng qua khung chat.
- **Chân trang:** "AutoLead · Đội P-102 Softmax · AI20K Build Phase Cohort 4".

## 11. Tour lần đầu đăng nhập (ADR-044)

Chạy hoàn toàn ở frontend, 0 token. **Tự bật** lần đầu vào app trên trình duyệt đó (nhớ bằng `localStorage`
như nút sáng / tối — bản live dùng chung một tài khoản demo nên không nhớ theo tài khoản), sau khi danh sách
lead tải xong. Bắt đầu tour thì chuyển về màn Lead và mở chat.

- **Khung:** nền tối mờ phủ màn, phần tử đang nói tới được khoét sáng + viền xanh; thẻ nhỏ cạnh đó: tiêu đề ·
  một đoạn · "2 / 6" · [Bỏ qua] · [Trước] · [Tiếp] (bước cuối: [Xong]). Esc = bỏ qua. Trong lúc tour, bấm vào
  app không có tác dụng. Bỏ qua hay Xong đều tính là đã xem.
- **Xem lại:** menu avatar có mục "Xem lại hướng dẫn" (menu avatar luôn mở được; email + Đăng xuất chỉ hiện khi
  bật đăng nhập).

| # | Chỉ vào | Tiêu đề | Nội dung |
|---|---|---|---|
| 1 | Danh sách lead | Danh sách khách | Mỗi thẻ là một khách, xếp theo điểm từ cao xuống. Bấm tên để xem lịch sử ghi chú. |
| 2 | Ô điểm của thẻ đầu (bỏ bước nếu danh sách rỗng) | Điểm và lý do | Nút màu là Lead Score theo hạng hot / warm / cold. Mũi tên bên dưới mở "Vì sao nóng"; bấm kẹp giấy để xem câu gốc. |
| 3 | Ô tìm + lọc hạng | Tìm và lọc | Gõ tên hoặc mã khách (#12); bấm Hot / Warm / Cold để lọc theo hạng. |
| 4 | Sidebar chat | Trợ lý AI | Kể về khách bằng lời tự nhiên như nhắn cho đồng nghiệp: trợ lý thêm khách, cập nhật ghi chú, chấm lại điểm. Hỏi cũng được. |
| 5 | Ô nhập chat (cả nút "+") | Ghi kênh liên lạc | Kênh đặt trong ngoặc vuông: `SĐT [0912 345 678]` · `Zalo [..]` · `Messenger [..]`; thiếu ngoặc thì tin bị chặn. Kênh được che trước khi gửi AI. |
| 6 | Avatar | Xem lại hướng dẫn | Bấm avatar → "Xem lại hướng dẫn" để mở lại tour bất cứ lúc nào. |

## 12. Luồng AI: các bước trong chat + sơ đồ luồng (ADR-047)

Cho TVV và BGK thấy agent đang làm gì, phần nào AI làm, phần nào code làm (góp ý khách mời 09/10). Mockup PO duyệt 11/10.

- **Trong lúc chờ:** thay dòng trạng thái bằng danh sách bước hiện dần (✓ + nhãn + nhãn "AI" + thời gian); bước đang
  chạy có vòng quay cam. Chưa có bước nào thì vẫn hiện dòng trạng thái cũ.
- **(a) Dưới mỗi câu trả lời:** dòng nhỏ gấp / mở "9 bước · 12,6 s · 3 lần gọi AI · TTFT 3,1 s" + link **[Xem sơ đồ]**.
  Mở ra là danh sách bước như trên. Lượt bị chặn ở cổng vào chỉ có một bước "Cổng vào … chặn".
- **(b) Nút "Luồng AI"** ở dải xanh đầu khung chat (cạnh kính lúp) → panel nổi bên trái khung chat (rộng ~600px, nút X
  đóng). Sơ đồ cố định: Cổng vào → Agent → Tool đọc / ghi (mũi tên nét đứt "lặp tới khi xong" về Agent); khung nét đứt
  "Bên trong tool": Kiểm trích dẫn → Ghi trường, mốc → Chấm điểm → Vá tóm tắt, và Đọc ghi chú, trả lời; dưới cùng
  Soạn trả lời. Bước AI tím, bước code xám, chú thích "AI (LLM) · Code"; bước không dùng trong lượt thì mờ; bước đang
  chạy viền cam; xong ghi thời gian ("2 lần · 8,8 s" khi chạy nhiều lần). Mặc định là lượt gần nhất (đang chạy thì
  sáng theo thời gian thực); [Xem sơ đồ] ở một câu trả lời cũ thì hiện lượt đó.
- **[Phát lại]:** sáng lần lượt từng bước theo thứ tự đọc (Tool trước các bước bên trong nó), mỗi bước 0,45–1,4 s.
- **Một màn luồng chi tiết (đề xuất tài liệu nội bộ, chờ PO chốt):** thay sơ đồ cố định ở trên;
  panel chiếm phần bên trái khung chat. Thanh tóm tắt: trạng thái · bước · tổng · TTFT · số lần gọi AI · token · model.
  Luồng chạy từ trên xuống theo đúng lượt: "Tin của tư vấn viên" → Cổng vào → Agent vòng 1 → (mũi tên "gọi
  <tool>") Tool → (mũi tên nét đứt "↻ kết quả → Agent, vòng 2") Agent vòng 2 → … → Soạn trả lời → "Câu trả lời trong
  khung chat". Mỗi bước là một ô (AI tím, code xám; bước đang chạy realtime viền vàng, cả dòng bước trong chat) có thanh thời gian nhỏ, và chi tiết nằm ngay
  trong ô — Cổng vào: từng mục kiểm (qua / chặn tại đây / bỏ qua), số mục PII đã che, câu LLM nhận; Agent: vòng
  *n*/tối đa, đầu vào, quyết định (tool + bảng tham số), token vào / ra / suy luận; Tool: tham số vào, luồng con các
  bước bên trong (khung nét đứt), kết quả trả cho Agent; Ghi: trường cũ → mới (kênh liên lạc chỉ hiện "đã lưu");
  Chấm điểm: điểm, hạng, lý do; Đọc ghi chú: câu hỏi, trả lời, trích dẫn; Soạn trả lời: respond, khối đã soạn. Ô mở
  sẵn, bấm tiêu đề để gấp; nút [Thu gọn tất cả]. Mỗi phần trong ô có nhãn **VÀO** (xanh dương: bước đọc gì) / **XỬ LÝ** (vàng
  cam: bước làm gì) / **RA** (xanh lá: bước tạo ra gì). Agent: ngữ cảnh gửi LLM từng tin (Hệ thống, Tư vấn viên, Agent,
  Kết quả tool) + các tool được phép gọi (tool đã chọn tô tím); quyết định viết như lời gọi hàm có tô màu; thanh thời
  gian TTFT / sinh tiếp và thanh token vào / ra. Tool: lời gọi hàm → luồng con → kết quả trong khung kiểu terminal.
  Kiểm trích dẫn: từng tín hiệu / dòng xe / mốc giữ lại kèm câu trích, câu bị loại gạch ngang. Ghi: trường cũ (gạch) →
  mới (xanh lá). Chấm điểm: điểm cũ → mới + chênh lệch + hạng, biểu đồ thanh đóng góp từng luật barem. Soạn trả lời:
  lời gọi respond và nội dung từng khối hiện trong chat. Bên trong mỗi ô cũng sáng vàng **từng phần một**, đúng thứ tự
  luồng: Cổng vào từng mục kiểm → che PII → câu LLM nhận; Agent: Đầu vào → Quyết định → Token; Tool: Tham số (gửi ngay
  khi tool bắt đầu) → từng bước bên trong → Kết quả. Khi chat: con trỏ vàng chạy theo các bước vừa xong (~0,3 s mỗi
  phần, nhanh hơn khi bị tụt lại); lúc chờ LLM thì chỉ ô đang chạy sáng. Phát lại có hai nút: [Phát lại toàn bộ] tự chạy lại con trỏ
  đó chậm hơn (~0,65 s mỗi phần), ô chưa tới mờ đi, tự cuộn theo; [Chạy từng bước] như chạy từng cell notebook: dải
  vàng "Phần 5/19 · Cổng vào › Câu LLM nhận" + [◀ Trước] [▶ Bước tiếp] [⏭ Chạy hết] [■ Dừng], phím Shift+Enter / →
  bước tiếp, ← lùi, Esc dừng; mỗi khối có nút ▶ bên trái tiêu đề để chạy tới khối đó.
  Bấm một dòng bước dưới câu trả lời → mở panel và cuộn tới đúng ô đó.
  Dòng cuối panel: "AI chỉ đọc câu và viết tóm tắt; điểm do code chấm theo barem của hãng."

## 13. Đọc ảnh chụp đoạn chat (ADR-043, ADR-049)

Tư vấn viên đưa ảnh chụp đoạn chat Zalo / Messenger vào hệ thống thay vì gõ lại. Code tách bong bóng và nhận ai nói,
VLM chỉ chép chữ; tư vấn viên duyệt từng dòng trước khi ghi.

- **Nút "+" → "Ảnh chụp đoạn chat":** khi mở menu, giao diện hỏi `GET /chat/image/status`. VLM chạy thì mục bật, dòng
  phụ "VLM vintern · trên máy chủ"; không chạy thì mục mờ, dòng phụ ghi lý do (chưa chạy / ngoài máy chưa được phép).
- **Modal (rộng ~1000px), thanh 4 bước:** Chọn ảnh — Đọc ảnh — Duyệt & chọn khách — Gửi vào chat.
  1. Vùng kéo thả / bấm chọn / dán Ctrl+V (PNG, JPG, WEBP ≤ 8 MB), kèm câu "Code tách bong bóng và nhận ai nói; VLM
     chỉ chép chữ. Bạn duyệt từng dòng trước khi ghi."
  2. Trái: ảnh xem trước; nút [Đọc ảnh] → lớp phủ quay "Đang tách bong bóng và đọc chữ… (~15 giây mỗi ảnh)".
  3. Trái: ảnh với khung từng bong bóng, đánh số, xanh lá = KH, cam = TVV; dòng nhỏ "Messenger · 8 bong bóng · 12,8 s"
     + [Chọn ảnh khác]. Phải: "Duyệt từng dòng" — mỗi dòng: số thứ tự, nút người nói (KH / TVV, bấm để đổi), ô chữ sửa
     được, nút xoá; rê chuột vào dòng thì khung bong bóng tương ứng sáng vàng. Dòng có số: cảnh báo vàng "sẽ được che
     trước khi gửi AI, không lưu thành kênh liên lạc". [+ Thêm dòng]. Ô "Ghi cho khách nào?": mặc định "Để trợ lý tìm
     theo tên trong đoạn chat", hoặc chọn một khách trong danh sách.
  4. Chân modal: đếm "420 / 2.000 ký tự" (vượt thì đỏ, khoá nút) · [Huỷ] · [Gửi vào chat].
- **Sau khi gửi:** trong khung chat, tin của tư vấn viên có dòng nhỏ phía trên "Đoạn chat đọc từ ảnh chụp (đã duyệt)",
  nội dung là transcript nhiều dòng. Trợ lý trả lời như một lượt chat thường (ghi, hỏi xác nhận, hoàn tác); tóm tắt khách
  ghi nguồn "(ảnh dd/mm)".

## 14. Thông báo chờ máy chủ khởi động (PO chốt 15/10)

Backend chạy Render gói miễn phí: rảnh khoảng 15 phút là ngủ, request đầu tiên phải chờ máy chủ dậy (~30–60 giây).
Người dùng cần biết là đang chờ, không phải app hỏng.

- **Khi nào kiểm:** mở trang (mọi màn: landing, đăng nhập, app) và khi quay lại tab sau ≥ 14 phút để ở tab khác. Giao
  diện gọi `GET /health`; kiểm ngay lúc mở trang cũng đánh thức máy chủ sớm trong lúc người dùng đọc landing.
- **Hiện gì:** `/health` chưa trả lời sau 2,5 giây → thanh nhỏ nổi ở giữa mép trên màn hình, nền trắng (tối: đen), viền,
  icon quay, một dòng: "Máy chủ đang khởi động lại (bản demo chạy qua Render). Vui lòng chờ khoảng 30–60 giây…"
  (PO sửa câu 15/10). Thử lại mỗi 3 giây; trả lời được thì thanh tự ẩn. Trả lời nhanh (máy chủ đang thức) thì không hiện gì.
- **Quá 2 phút** vẫn không trả lời: chữ đổi thành "Máy chủ chưa phản hồi." + nút [Tải lại trang].
- Không chặn thao tác; không đổi màu ngoài mục 0.
