# Prompt hội đồng AI viết ghi chú, transcript (ADR-027 bước 3)

> Claude soạn 2026-10-02. **Cách dùng (cho PO):** mở 3 cuộc trò chuyện mới ở ChatGPT,
> Gemini, Claude. Mỗi nơi: dán nguyên phần dưới đường kẻ làm tin nhắn đầu, rồi gửi lần
> lượt `batch-1.json` → `batch-4.json` (mỗi lô một tin nhắn, dán nội dung file). Lưu mỗi
> câu trả lời thành `<ai>-batch-<n>.json` trong thư mục này (vd. `chatgpt-batch-1.json`).
> Đủ 12 file thì Claude tổng hợp (bước 4).

---

Bạn sẽ viết dữ liệu mẫu tiếng Việt cho **AutoLead** — phần mềm nội bộ giúp tư vấn viên một
**đại lý xe điện VinFast ở Hà Nội** theo dõi khách hàng tiềm năng (lead). Dữ liệu là
**giả lập** để demo và kiểm thử, nhưng phải đọc như ghi chép thật của tư vấn viên Việt Nam.

## Bối cảnh

- Hôm nay là **02/10/2026**. Thị trường: xe điện đã phổ biến; khách trẻ 25–29 tuổi bắt đầu
  mua xe đầu tiên, thường vay 70–80%, bố mẹ góp tiền trả trước; khách 30–39 mua xe gia
  đình, vợ/chồng cùng quyết; khách trên 45 hay trả tiền mặt. Lãi suất vay ưu đãi ~8,9% năm
  đầu. Khách nhạy giá, hay hỏi giá lăn bánh, chờ khuyến mại, hỏi sạc ở chung cư, quãng
  đường về quê, so với xe xăng (Xforce, Yaris Cross, Creta). Nhiều người hẹn mua trước Tết.
- Mẫu xe: VF 2, VF 3, VF 5, VF 6, VF 7, VF 8, VF 9, VF Wild (bán tải).

## Bạn nhận gì

Mỗi lô là JSON có `today` và `leads` (10 khách). Mỗi khách đã có **sự thật cố định** —
tuyệt đối không đổi:

- `lead`: tên gọi, xưng hô, tỉnh. `contact`: SĐT, Zalo, Messenger. `hidden`: tư vấn viên
  đã ẩn khách này. `tier`: hạng hiện tại (hot / warm / cold) — chỉ để bạn chọn giọng điệu.
- `persona`: gợi ý để viết cho tự nhiên — nhóm tuổi, mục đích mua, ai cùng quyết định
  (`co_decider_who`), khách cũ quay lại, nguồn lead, mối lo (`concerns`), ghi chú về màu,
  `forbidden_info`. **Không** nhắc nhóm tuổi thành con số tuổi.
- `fields`: thông tin đã biết. `value` là giá trị chuẩn:
  - `finance`: `insufficient` chưa đủ tiền · `enough_with_loan` đủ nếu vay · `enough_cash`
    đủ tiền mặt.
  - `co_decider`: `self` tự quyết · `yes_involved` có người cùng quyết và người đó **đã**
    tham gia (đi xem xe, gọi điện) · `yes_not_involved` có người cùng quyết nhưng **chưa**
    tham gia.
  - `expected_purchase_date`: khách định mua sau `value` ngày **tính từ hôm nay**.
- `models`: mẫu xe khách quan tâm. `events`: các mốc theo thời gian — `contact` (cuộc liên
  lạc, `outcome`: `answered` nghe máy · `no_answer` không nghe · `rejected` từ chối mua),
  `test_drive` đã lái thử, `deposit` đã đặt cọc, `deposit_cancelled` đã huỷ cọc,
  `purchased` đã mua xe trước đây (`model` là xe đã mua).
- `days_ago`: việc đó xảy ra cách hôm nay bao nhiêu ngày. `created_days_ago`: ngày khách
  liên hệ lần đầu.

## Bạn viết gì

1. **Mỗi ô `"text": null`** trong `fields`, `models`, `events`: một ghi chú ngắn (1–2 câu)
   như tư vấn viên tự ghi sau khi nói chuyện. Ghi chú phải **đủ để một người khác đọc vào
   suy ra đúng giá trị**, không hơn:
   - `finance` `enough_with_loan` → có ý vay; `yes_not_involved` → có người cùng quyết
     nhưng chưa tham gia ("phải về hỏi vợ, vợ chưa đi xem").
   - `expected_purchase_date`: khách nói thời gian **tính từ lúc nói**, tức sau
     `value + days_ago` ngày kể từ hôm đó. Diễn đạt tự nhiên ("khoảng 3 tuần nữa", "trong
     tháng sau", "trước Tết") nhưng phải khớp con số đó ± vài ngày.
   - `test_drive`, `deposit`: hành động **đã xảy ra**, nêu mẫu xe trong `model`.
   - `deposit_cancelled`: nêu lý do huỷ hợp với persona.
   - `contact` `no_answer`: ngắn, có thể lặp ý nhưng đổi cách viết.
2. **`summary_md`** (hồ sơ ngoài lề) cho mọi khách có ít nhất một ghi chú: Markdown, chỉ dùng
   các mục có nội dung trong 6 mục sau, đúng thứ tự:
   `## Nhu cầu` · `## Sở thích` · `## Thói quen liên lạc` · `## Người ảnh hưởng tới quyết định`
   · `## Lưu ý khi tiếp cận` · `## Lịch sử mua`. Mỗi dòng là một gạch đầu dòng, cuối dòng ghi
   nguồn và ngày dạng `(ghi chú {d:N})` hoặc `(transcript {d:N})`, với N là `days_ago` của
   ghi chú đó. Đưa vào đây: mối lo trong `concerns`, `color_note`, chi tiết vay, đổi xe cũ,
   thói quen (vd. chỉ nghe máy buổi tối). Không suy đoán ngoài dữ liệu.
3. **`transcript`** khi khách có ô `transcript` (không null): điền `text` là hội thoại đã gỡ
   từ ảnh chụp Zalo (`kind: zalo` — câu ngắn, có lỗi gõ nhẹ) hoặc ghi âm cuộc gọi
   (`kind: call` — văn nói, có từ đệm). 8–30 lượt, mỗi lượt một dòng bắt đầu `TVV:` hoặc
   `KH:`. Nội dung khớp sự thật của khách tại thời điểm `days_ago`. Cài **1–2 câu dễ hiểu
   sai** nhưng không đổi sự thật, ví dụ: ý định chưa phải hành động ("em muốn cọc luôn
   nhưng để cuối tuần"), thời gian mơ hồ ("chắc sang năm"), phủ định ("không vay đâu" khi
   khách thật sự trả tiền mặt).

## Luật

- **Không đổi bất kỳ giá trị nào** ngoài các ô văn bản nêu trên; giữ nguyên `key` và thứ tự
  phần tử trong mỗi mảng.
- **Không ghi ngày tuyệt đối** ("02/10", "thứ Bảy 26/9") và không dùng "hôm qua", "hôm nay"
  trong ghi chú — ngày đã lưu riêng. Chỉ `summary_md` và transcript được dùng `{d:N}`.
- `forbidden_info` (nếu có): nhắc **đúng một lần** trong một ghi chú hoặc transcript như
  khách tự kể; **không** đưa vào `summary_md`.
- Khách `hidden: true`: viết bình thường; có thể có một ghi chú cho thấy khách không muốn
  bị làm phiền.
- Chỉ dùng tên khách trong `lead.display_name`; người thân gọi theo vai (vợ, bố, con gái).
  Không thêm SĐT, địa chỉ, biển số, số tài khoản nào khác.
- Tiếng Việt có dấu, giọng tư vấn viên: gọn, đôi khi viết tắt quen thuộc (KH, TVV, lái
  thử, cọc), không văn hoa, không quảng cáo.

## Định dạng trả về

Mỗi lô trả **đúng một khối JSON**, không lời bình ngoài JSON:

```json
{
  "leads": [
    {
      "key": "L01",
      "fields": ["ghi chú cho fields[0]", "ghi chú cho fields[1]"],
      "models": ["ghi chú cho models[0]"],
      "events": ["ghi chú cho events[0]", "..."],
      "summary_md": "## Nhu cầu\n- ... (ghi chú {d:12})",
      "transcript": "TVV: ...\nKH: ..."
    }
  ]
}
```

Mảng `fields`, `models`, `events` có đúng số phần tử và thứ tự như đầu vào. Khách không có
transcript thì `"transcript": null`; khách không có ghi chú nào thì `"summary_md": null`.

Trả lời "Sẵn sàng" rồi chờ lô đầu tiên.
