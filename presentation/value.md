# Giá trị cốt lõi của AutoLead

> Nháp — PO cùng Claude viết 11/10, căn cứ cho pitch, video, landing và tour. Gộp góp ý khách mời 09/10 mục 3, 4, 6, 8
> (tài liệu nội bộ). Spec gốc: `docs/spec/problem.md`, `docs/spec/goals.md`.

## Câu lõi

**Tri thức của hãng tới tay mọi tư vấn viên; dữ liệu khách sạch quay về hãng — chỉ qua một khung chat.**

## Đối tượng

| Đối tượng | Vai trò |
|---|---|
| Tư vấn viên (TVV) đại lý xe điện | Người dùng hằng ngày |
| Hãng xe | Người trả tiền: cấp hệ thống cho mạng lưới đại lý, sở hữu barem chấm điểm (ADR-008) |

## Vòng trao đổi hai chiều

```mermaid
graph LR
    H["Hãng xe<br/>barem chấm điểm"] -- "tri thức chấm điểm" --> A["AutoLead"]
    T["Tư vấn viên"] -- "kể về khách qua chat" --> A
    A -- "bao quát + lý do có minh chứng · trí nhớ từng khách" --> T
    A -- "dữ liệu khách sạch" --> H
    H -. "chỉnh barem từ dữ liệu thật (tầm nhìn)" .-> H
```

## Giá trị cho tư vấn viên

### 1. Nhìn bao quát toàn bộ khách, biết ưu tiên ai — và vì sao

- **Nỗi đau:** nhiều khách rải rác ở điện thoại, Zalo, Messenger, sổ tay; xếp ưu tiên theo cảm tính nên lead nóng bị bỏ
  lỡ, lead nguội ngốn thời gian. Có điểm số mà kiểu hộp đen thì TVV không tin, không biết nên nói gì với khách.
- **AutoLead:**
  - Một danh sách mọi khách (mới lẫn đã mua), xếp hot / warm / cold; độ gấp tự đổi theo ngày khách dự định mua, TVV
    không phải làm gì; hỏi chat để lọc nhiều khách ("khách nào lái thử tuần này?").
  - Mỗi khách tối đa 5 lý do bằng lời, mỗi lý do trỏ về câu ghi chú gốc (nút kẹp giấy). Điểm do **barem của hãng**
    quyết — tri thức bán hàng của hãng tới tay mọi TVV, kể cả người mới; cùng tín hiệu thì cùng điểm.
- **Minh chứng trong sản phẩm:** màn Lead (đếm theo hạng, lọc, tìm, Expand all) · thẻ lead + kẹp giấy · hỏi "vì sao anh
  Toàn hot?" (tool `explain_score`) · tool `search_leads`.

### 2. Trí nhớ dài hạn về từng khách

- **Nỗi đau:** quên chi tiết đã biết về khách (vợ muốn màu gì, hẹn lái thử ngày nào, đã cọc chưa) — nhất là khi khách
  quay lại sau vài tuần, vài tháng.
- **AutoLead:** tóm tắt từng khách tự cập nhật sau mỗi lần kể; dòng thời gian các mốc có ngày; nguyên văn ghi chú giữ
  mãi (chỉ thêm, không xoá); hỏi lại bất kỳ lúc nào ("anh Toàn đang thế nào?").
- **Minh chứng trong sản phẩm:** `summary_md` trên thẻ · màn chi tiết + dòng thời gian · tool `ask_about_lead`.

### 3. Tương tác theo cách mới: chat thay vì điền form

- **Nỗi đau:** CRM kiểu cũ bắt mở từng khách, tìm đúng ô, điền từng mục — TVV ngại nên ghi chú bỏ dở, dữ liệu thiếu.
- **AutoLead:** theo xu hướng dùng phần mềm mới — nói với hệ thống bằng câu tự nhiên, như nhắn Zalo, thay vì thao tác
  từng mục. Kể về khách ngay sau cuộc gọi, hệ thống tự tách thành các trường; hỏi lại khách cũ cũng bằng câu thường. Có
  sẵn bảng khách thì nạp Excel một lần. Không chắc thì hệ thống hỏi lại, sai thì hoàn tác.
- **Minh chứng trong sản phẩm:** sidebar chat (ghi, xác nhận, hoàn tác, hỏi đáp) · nạp Excel qua nút "+".
- **Đo được:** "cập nhật một lead ≤ 30 giây, nhanh hơn ≥ 3 lần nhập tay" (`docs/spec/goals.md`, chưa đo).

**Agent, không phải chatbot hay RAG:** khung chat là cách điều khiển cả hệ thống — hỏi để đọc, kể để ghi. Agent có 13
tool, 7 tool thay đổi trạng thái hệ thống:

| Đọc (6) | Ghi / thay đổi hệ thống (7) |
|---|---|
| Tìm khách · hỏi về một khách · lọc nhiều khách · tồn kho · khuyến mại · giải thích điểm | Tạo khách · ghi ghi chú (→ trường, mốc, chấm lại điểm, vá tóm tắt) · ghi mua xe · ẩn · hiện lại · đánh dấu không hợp lệ · hoàn tác |

- Chat là **cổng ghi dữ liệu** của hệ thống (`docs/spec/scope.md`; ngoại lệ duy nhất: nạp Excel) — mọi thay đổi trên
  màn Lead đi từ một câu chat. RAG chỉ lấy tài liệu để trả lời, không đổi gì.
- Ghi có kiểm soát: ghi đè, mua xe, ẩn khách phải bấm xác nhận · mọi lệnh ghi hoàn tác được · mỗi lượt có nhật ký.
- Không dùng vector DB: tra cứu bằng SQL và đọc thẳng ghi chú gốc của đúng khách đó, nên trích dẫn luôn trúng.

## Giá trị cho hãng xe

### 4. Dữ liệu khách mua xe sạch

"Sạch" nghĩa là:

- **Có cấu trúc:** cùng một bộ trường cho mọi đại lý — tài chính, gia đình đồng thuận, mẫu xe quan tâm, thời điểm,
  các mốc lái thử / cọc / mua.
- **Có nguồn gốc:** mỗi dữ liệu trỏ về câu gốc và ngày ghi, kiểm lại được.
- **Tôn trọng dữ liệu cá nhân:** SĐT, họ tên bị che trước khi gửi LLM; về hãng chỉ là dữ liệu ẩn danh (ADR-008).

Dùng để làm gì (**tầm nhìn**, MVP chưa có màn phía hãng): chỉnh barem bằng kết quả bán thật · thấy nhu cầu thị trường
(mẫu xe được hỏi nhiều, khách rớt ở bước nào) · phát hành barem mới cho cả mạng lưới cùng lúc.

**Minh chứng trong sản phẩm:** màn chi tiết khách — câu chat lộn xộn thành trường có cấu trúc, có kẹp giấy về câu gốc.

## AI và dữ liệu trong sản phẩm

### AI làm gì, không làm gì

| AI làm (LLM) | Không phải AI (code) |
|---|---|
| Hiểu câu, chọn việc cần làm (tool) | Che PII, chặn câu giống lệnh hệ thống (cổng vào) |
| Trích tín hiệu từ ghi chú | Kiểm trích dẫn có thật trong câu gốc |
| Cập nhật tóm tắt từng khách | **Chấm điểm** theo barem của hãng |
| Trả lời câu hỏi về một khách | Ghi DB, hoàn tác, tra tồn kho, khuyến mại |

AI **không**: tự chấm điểm · tự ghi khi chưa chắc (hỏi xác nhận) · liên hệ khách · tư vấn giá.

### Nguồn dữ liệu và độ sạch

| Nguồn | Độ sạch đầu vào | Xử lý |
|---|---|---|
| Ghi chú / chat của TVV | Bẩn: viết tắt, không dấu, lẫn nhiều khách | AI đọc; tên / kênh liên lạc nhập bằng cú pháp ngoặc, che trước LLM |
| File Excel khách của đại lý | Bẩn: banner, ô gộp, SĐT mất số 0, ngày lộn định dạng | Code chuẩn hoá; chỗ không chắc hỏi TVV; dòng thiếu tên / kênh / nhu cầu không nạp |
| Danh mục xe, tồn kho, khuyến mại | Mock sạch | Code tra cứu; câu trả lời là khối do backend dựng, AI không viết lại số liệu |
| Ảnh chụp chat | Chưa làm (Could, ADR-043) | — |

**LLM trong nạp Excel:** chỉ đọc phần chữ tự do của mỗi dòng (ghi chú, tình hình, trạng thái) để trích tín hiệu kèm
trích dẫn và cập nhật tóm tắt. Phần có cấu trúc (tìm dòng tiêu đề, ghép cột, chuẩn hoá SĐT / ngày / mẫu xe, phát hiện
trùng) do code làm, 0 token — chắc, rẻ, tên và SĐT không tới LLM. Future work: LLM gợi ý ghép cột lạ, nhận ra trùng mờ.

## Ranh giới xử lý dữ liệu

**Nguyên tắc:** chắc thì tự xử lý · không chắc thì hỏi người nhập · sai luật thì chặn và hướng dẫn · nội dung đúng hay
sai là trách nhiệm người nhập — nhưng mọi thứ có dấu vết (câu gốc, lịch sử) và hoàn tác được.

| Mức | Ai | Ví dụ |
|---|---|---|
| ① Tự xử lý | Code (0 token) hoặc AI | Che SĐT · quy đổi "hôm thứ Bảy" ra ngày · `vf3` → VF 3 · "muốn cọc" ≠ "đã cọc" |
| ② Hỏi lại người nhập | Hệ thống hỏi, TVV quyết | Trùng tên / "anh ấy" · ghi đè giá trị cũ · cột Excel lạ · kể lại mốc đã có |
| ③ Chặn + hướng dẫn | Code | Sai cú pháp kênh liên lạc · tạo khách thiếu tên / kênh / nhu cầu · câu giống lệnh hệ thống |
| ④ Trách nhiệm người nhập | TVV, quy trình đại lý | Nói sai sự thật · nhập nhầm SĐT người khác · thời điểm mơ hồ ("chắc sang năm") · cất file gốc, bàn giao khi nghỉ |
| ⑤ Hệ thống khác | Ngoài AutoLead (đang mock) | Xem bảng dưới |

**Vùng xám:**

- **Nhiều khách chung một SĐT** (vợ chồng, người nhà, số công ty): một SĐT chỉ thuộc một hồ sơ; người thứ hai thì TVV
  tạo bằng kênh khác (`Zalo [..]`, `Messenger [..]`) — hệ thống hướng dẫn ngay khi trùng. Khoá kết hợp nhiều kênh, gộp
  hồ sơ trùng là việc của hệ thống dữ liệu khách tập trung của hãng (⑤).
- **Dữ liệu cũ lẫn mới khi nạp Excel** (trùng khách, file bàn giao duy nhất, TVV cũ đã nghỉ): dòng trùng khách đã có
  thì TVV chọn gộp ghi chú vào khách đó — giữ nguồn "file, dòng" nên không mất dấu. AutoLead cam kết cái gì đã nạp thì
  không mất dấu; cất file gốc, bàn giao là quy trình của đại lý. Thông tin TVV phụ trách cũ là dữ liệu nhân sự, không lưu.

**Hệ thống khác và cách đang mock:**

| Việc | Thực tế thuộc về | Hiện mock |
|---|---|---|
| Gom lead đa kênh (website, fanpage, hotline) | CRM / marketing của hãng | Non-goal; TVV tạo khách qua chat hoặc nạp Excel |
| Danh mục xe, tồn kho, khuyến mại | DMS của hãng | `catalog.json`: giá niêm yết thật 9/2026; màu, tồn kho, khuyến mại mock |
| Chứng từ đặt cọc, mua xe | Hệ thống bán hàng / kế toán đại lý | TVV kể qua chat, có bước xác nhận |
| Lịch sử khách cũ | CRM cũ của đại lý | 40 lead mock (ADR-027) + nạp Excel |
| Gộp hồ sơ trùng, khoá kết hợp nhiều kênh | Hệ thống dữ liệu khách tập trung của hãng | Một SĐT một hồ sơ + TVV chọn kênh khác |
| Đồng ý xử lý dữ liệu (NĐ 13/2023) | Quy trình pháp chế | Chưa làm (`docs/spec/scope.md`) |
| Tài khoản, phân quyền nhiều TVV | SSO / HR của hãng | Một tài khoản demo chung (ADR-031) |
| Ảnh chụp đoạn chat | — | Transcript có sẵn (mock); đọc ảnh bằng VLM là Could |

## Giá trị ↔ tính năng (căn cứ chọn việc hoàn thiện trước video 13/10)

| Giá trị | Tính năng chứng minh | Hiện trạng |
|---|---|---|
| 1. Bao quát, ưu tiên, có lý do | Màn Lead · lọc qua chat · lý do + kẹp giấy · `explain_score` · sơ đồ luồng (AI đọc, code chấm) | Có; sơ đồ luồng chưa làm |
| 2. Trí nhớ dài hạn | Tóm tắt tự cập nhật · dòng thời gian · `ask_about_lead` | Có |
| 3. Chat thay vì điền form | Chat ghi + xác nhận + hoàn tác + hỏi đáp · nạp Excel | Có |
| 4. Dữ liệu sạch cho hãng | Màn chi tiết: trường có cấu trúc + nguồn gốc | Có; chưa có màn phía hãng |

## Nói thật khi pitch

- Barem hiện là **mock v0**: hệ thống là khung chứa tri thức của hãng; bản demo dùng barem mẫu, hãng thay barem thật
  không phải sửa code.
- **Chưa có số đo nỗi đau** (thời gian nhập CRM, tỉ lệ lead nóng bị bỏ lỡ); "cập nhật một lead ≤ 30 giây, nhanh hơn ≥ 3
  lần nhập tay" là mục tiêu ở `docs/spec/goals.md`, chưa đo.
- Phần dữ liệu về hãng và vòng chỉnh barem là **tầm nhìn**, MVP chưa có màn phía hãng.
- Ghi chú **không dấu**: bản sửa đọc ghi chú (A2, ADR-048) đã merge (PR #107) và deploy 14/10 (PR #115).
- Nạp Excel là **bản thô sơ cho demo**: chưa kiểm chứng với file thật của đại lý (ADR-045).
