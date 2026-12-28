# Kiến trúc AutoLead (bản tóm tắt)

> Tài liệu này viết cho người chấm, mentor và thành viên mới của dự án. Bản chi tiết dành cho lập
> trình viên (các bảng dữ liệu, cấu hình triển khai, lý do của từng lựa chọn) nằm ở
> [`ARCHITECTURE.md`](../ARCHITECTURE.md).
> Cập nhật: 04/10/2026.

## 1. AutoLead giải quyết vấn đề gì

Tư vấn viên ở đại lý xe điện phải chăm sóc hàng chục khách cùng lúc. Thông tin về khách nằm rải
rác ở nhiều nơi: cuộc gọi, tin nhắn Zalo, ghi chú tay. Vì vậy họ khó biết nên gọi cho ai trước, và
dễ bỏ lỡ những khách sắp mua.

AutoLead làm hai việc:

1. **Chấm điểm từng khách từ 0 đến 100** và chia thành ba hạng: nóng (hot, từ 70 điểm), ấm (warm,
   40–69) và lạnh (cold, dưới 40). Điểm của mỗi khách luôn kèm lý do, chẳng hạn "Đã lái thử" hay
   "Đủ tài chính nếu vay". Bấm vào một lý do sẽ thấy nguyên văn ghi chú làm căn cứ.
2. **Cho tư vấn viên cập nhật thông tin khách bằng tin nhắn viết tự do.** Ví dụ, tư vấn viên gõ:
   "anh Dũng #21 vay được 70%, cuối tháng lấy xe". Hệ thống đọc hiểu câu này, ghi thông tin vào
   hồ sơ khách rồi chấm lại điểm. Tư vấn viên không phải điền biểu mẫu.

Nguyên tắc xuyên suốt: **AI chỉ đọc hiểu câu chữ, không tự chấm điểm.** Điểm do một bộ quy tắc
cố định tính ra (gọi là *barem*), nên cùng một hồ sơ luôn ra cùng một điểm nếu được chấm cùng một ngày, vì căn bản điểm còn phụ thuộc vào ngày được chấm tính số ngày còn lại đến lúc khách mua, và điểm nào cũng giải
thích được.

## 2. Các thành phần chính

```mermaid
graph TB
    U["Tư vấn viên<br/>(trình duyệt)"]
    subgraph FE["Giao diện web"]
        L["Màn danh sách khách<br/>điểm, hạng, lý do"]
        C["Khung chat với trợ lý"]
        K["Màn danh mục xe<br/>giá, màu, tồn kho"]
    end
    subgraph BE["Máy chủ (backend)"]
        R["API tra cứu<br/>trả dữ liệu cho các màn"]
        G["Cổng kiểm tra tin nhắn<br/>che thông tin cá nhân, chặn câu tấn công"]
        A["Trợ lý AI<br/>quyết định cần làm gì"]
        T["Các chức năng (tool)<br/>ghi chú, tạo khách, tra cứu, hoàn tác…"]
        S["Bộ chấm điểm<br/>theo barem"]
    end
    DB[("Cơ sở dữ liệu<br/>hồ sơ khách, ghi chú gốc,<br/>lịch sử điểm, danh mục xe")]
    LLM(["Mô hình ngôn ngữ<br/>gpt-oss-120b (FPT AI Factory)"])
    U --> FE
    L & K --> R --> DB
    C --> G --> A
    A <--> LLM
    A --> T --> S
    T --> DB
    S --> DB
```

| Thành phần | Làm gì |
|---|---|
| Giao diện web | Hiển thị danh sách khách xếp theo điểm, hồ sơ chi tiết của từng khách, danh mục xe và khung chat. Giao diện chỉ hiển thị; việc chấm điểm và ghi dữ liệu đều do máy chủ làm. |
| API tra cứu | Trả dữ liệu cho các màn hình: danh sách khách, hồ sơ, danh mục xe. Phần này không gọi AI. |
| Cổng kiểm tra tin nhắn | Kiểm tra mọi tin nhắn trước khi gửi cho AI: che số điện thoại và thông tin cá nhân, chặn những câu cố tình điều khiển AI (ví dụ "bỏ qua mọi chỉ dẫn"). Tin bị chặn không được gửi tới AI nên không tốn chi phí. |
| Trợ lý AI | Đọc tin nhắn rồi quyết định gọi chức năng nào, với thông tin gì: ghi cho khách nào, tài chính ra sao, đã lái thử chưa… Trợ lý không ghi thẳng vào cơ sở dữ liệu mà phải đi qua các chức năng. |
| Các chức năng (tool) | Có 13 chức năng: tìm khách, ghi chú, tạo khách, ghi nhận khách đã mua xe, ẩn khách, hiện lại khách, đánh dấu khách không hợp lệ, hỏi về một khách, lọc khách, tra tồn kho, tra khuyến mại, giải thích điểm và hoàn tác. Các chức năng có ghi dữ liệu đều kiểm tra lại thông tin AI đưa vào trước khi ghi (xem mục 5). |
| Bộ chấm điểm | Tính điểm theo barem, dựa trên: khả năng tài chính, người cùng quyết định, số mẫu xe đang cân nhắc, đã lái thử hay đặt cọc chưa, dự định mua khi nào, và khách có nghe máy hay từ chối khi được gọi. Barem lưu trong một tệp cấu hình có đánh số phiên bản. Bản hiện tại (v0) mới là bản thử, chưa dựa trên số liệu thật. |
| Cơ sở dữ liệu | Lưu hồ sơ khách vào database, **nguyên văn mọi ghi chú** (chỉ thêm mới, không sửa), lịch sử thay đổi của từng thông tin, lịch sử điểm và danh mục xe. Số điện thoại và họ tên đầy đủ nằm ở bảng riêng, không bao giờ được gửi cho AI. |

## 3. Một tin nhắn được xử lý thế nào

Ví dụ: tư vấn viên gõ "anh Dũng #21 vay được 70%".

```mermaid
sequenceDiagram
    participant S as Tư vấn viên
    participant B as Máy chủ
    participant L as Mô hình ngôn ngữ
    participant D as Cơ sở dữ liệu
    S->>B: "anh Dũng #21 vay được 70%"
    B->>B: Cổng kiểm tra: che thông tin cá nhân, chặn câu tấn công
    B->>L: Tin nhắn đã che + danh sách chức năng
    L->>B: Gọi "ghi chú" cho khách #21: tài chính = đủ nếu vay,<br/>căn cứ = "vay được 70%"
    B->>B: Kiểm tra: khách #21 có được nhắc trong tin không?<br/>Câu trích có đúng nguyên văn trong tin không?
    B->>D: Lưu ghi chú gốc, cập nhật tài chính, chấm lại điểm
    B->>L: Báo kết quả: đã ghi
    L->>B: Kết thúc lượt
    B->>S: "Đã cập nhật Anh Dũng (#21)": thông tin vừa đổi,<br/>điểm và hạng mới, nút Hoàn tác
```

Một số trường hợp đặc biệt:

- **Thông tin mới khác thông tin cũ:** ví dụ hồ sơ đã có thông tin tài chính mà tin nhắn mới đưa nói khác đi,
  hệ thống sẽ hỏi lại kèm nút xác nhận chứ không tự ghi đè.
- **Không rõ là khách nào:** nếu có hai khách trùng tên, hệ thống hiện nút để tư vấn viên chọn; nếu
  tin chỉ nói "anh ấy", hệ thống hỏi lại.
- **Hoàn tác:** Trong một chat session đều có khả năng rollback về các lần trước,bắt đầu từ lần gần nhất. Hoàn tác
  đưa thông tin về như cũ nhưng không xoá dữ liệu: ghi chú gốc vẫn còn, chỉ bị đánh dấu là đã huỷ.
- **AI gặp sự cố:** ghi chú vẫn được lưu nguyên văn và sẽ được xử lý lại khi tư vấn viên mở session
  chat tiếp theo, nên không mất thông tin.

## 4. Triển khai (deployment)

```mermaid
graph LR
    U["Trình duyệt<br/>tư vấn viên"] --> V["Vercel<br/>giao diện web<br/>c4-app-102.vercel.app"]
    V -- "chuyển tiếp yêu cầu /api" --> R["Render (Singapore)<br/>máy chủ FastAPI + trợ lý AI<br/>chạy trong Docker"]
    U -- "đăng nhập" --> SA["Supabase Auth<br/>xác thực tài khoản"]
    R -- "kiểm tra phiên đăng nhập" --> SA
    R --> PG[("Supabase Postgres<br/>cơ sở dữ liệu")]
    R --> F(["FPT AI Factory<br/>mô hình gpt-oss-120b"])
    R -.-> LF(["Langfuse<br/>theo dõi từng lượt AI"])
    H["Docker Hub<br/>Docker image của máy chủ"] --> R
```

| Phần | Đặt ở đâu | Ghi chú |
|---|---|---|
| Giao diện web | Vercel | Bản build tĩnh của ứng dụng React. Bản live: <https://c4-app-102.vercel.app> |
| Máy chủ + trợ lý AI | Render, khu vực Singapore | Chạy từ Docker image trên Docker Hub. Gói miễn phí tự tạm dừng khi không có ai dùng, nên lần truy cập đầu tiên phải chờ khoảng 1 phút để máy chủ khởi động lại |
| Cơ sở dữ liệu | Supabase Postgres | Đã khoá truy cập công khai qua API của Supabase; chỉ máy chủ của đội đọc và ghi được |
| Đăng nhập | Supabase Auth | Mọi yêu cầu tới máy chủ phải kèm phiên đăng nhập hợp lệ |
| Mô hình ngôn ngữ | FPT AI Factory | Chỉ nhận văn bản đã che thông tin cá nhân |
| Theo dõi AI | Langfuse (bật khi có key) | Ghi lại từng lượt: AI gọi chức năng nào, mất bao lâu, tốn bao nhiêu token |

Khi phát triển trên máy cá nhân, cơ sở dữ liệu chạy bằng Docker và ứng dụng không yêu cầu đăng nhập.

## 5. An toàn và kiểm soát AI

| Rủi ro | Cách kiểm soát |
|---|---|
| Lộ thông tin cá nhân của khách | Che số điện thoại, email, số CCCD, biển số xe trước khi gửi cho AI. Kênh liên lạc (SĐT, Zalo, Messenger) cần đặt trong ngoặc vuông, ví dụ SĐT [0912 345 678], để hệ thống tự lưu vào hồ sơ mà AI không nhìn thấy để đảm bảo tính năng bảo mật thông tin khách hàng. |
| Người dùng cố điều khiển AI làm việc khác | Cổng kiểm tra chặn các mẫu câu tấn công, kể cả khi viết không dấu, dùng chữ Kirin (chữ Nga) trông giống chữ Latin, hoặc mã hoá base64. Thông tin cũ của khách được đưa cho AI dạng read-only, không phải mệnh lệnh |
| AI bịa thông tin | Mỗi thông tin AI muốn ghi phải kèm câu trích **nguyên văn** từ tin nhắn. Máy chủ kiểm tra lại bằng code; câu trích không khớp thì bỏ thông tin đó |
| AI ghi nhầm khách | Chỉ ghi cho khách được nhắc tên hoặc mã ngay trong tin nhắn đó. Nếu trùng tên, hệ thống hiện nút để tư vấn viên chọn |
| AI làm sai việc quan trọng | Ghi đè thông tin cũ, ghi nhận đã mua xe, huỷ cọc, ẩn hoặc hiện lại khách, đánh dấu khách không hợp lệ đều phải bấm nút xác nhận. Hệ thống không có chức năng xoá |
| Lỗi khó phát hiện | Mỗi lượt chat được ghi nhật ký (chức năng đã gọi, thời gian xử lý, lỗi nếu có). Tư vấn viên bấm "Báo sai" khi thấy AI làm sai. Nhật ký cũ hơn 90 ngày được xoá bằng script dọn dẹp (`python -m src.db.retention`, hiện chạy tay) |

## 6. Đánh giá chất lượng

Trợ lý AI được đánh giá trên một bộ tình huống mẫu, chạy với mô hình thật (lệnh `python -m eval.run`).
Kết quả mới nhất: [`eval/results/report.md`](../eval/results/report.md). Cách đánh giá và các chỉ
số: [`docs/testing.md`](testing.md) mục 2.

## 7. Công nghệ

| Hạng mục | Lựa chọn |
|---|---|
| Giao diện | React, Vite, Tailwind |
| Máy chủ | Python, FastAPI |
| Trợ lý AI | Vòng lặp ReAct (AI suy luận rồi gọi chức năng, tối đa 6 bước mỗi lượt), dùng LangChain |
| Mô hình ngôn ngữ | `gpt-oss-120b` qua FPT AI Factory |
| Cơ sở dữ liệu | PostgreSQL (Supabase); quản lý thay đổi cấu trúc bảng (migration) bằng Alembic |
| Kiểm thử | pytest; ruff (kiểm tra lỗi và định dạng code); bộ đánh giá agent trong thư mục `eval/` |
