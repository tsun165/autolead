# Thứ tự theo góc nhìn người bán xe — thứ tự mô phỏng, không phải người chấm A hay người chấm B xếp; từ tối 08/10 chỉ dùng phá hoà

> Soạn 07/10/2026 bằng mô phỏng: đóng vai tư vấn viên đại lý ô tô, trả lời câu "sáng mai nên gọi ai
> trước" cho ba bộ xếp hạng. Đây là **một người xếp mô phỏng**, cùng loại nguồn với các bản phỏng vấn mô phỏng ở
> `finalize.md`. Ngày 08/10, để kịp hạn, ba thứ tự dưới đây được rà lại theo cách
> nghĩ "việc cần làm hôm nay" (giữ nguyên cả ba) và tạm điền vào `thu_tu.chot`.
> `thu_tu.cham_b` vẫn để trống. Người chấm A tự xếp mù D-XH-01, T-XH-02 cùng ngày, theo cảm tính; T-XH-01 người chấm A chưa xếp.
>
> Tối 08/10: người chấm B đã xếp mù ba bộ, người chấm A xếp thêm T-XH-01 (không mù). Người chấm A báo hai người đã thống nhất
> chốt `thu_tu.chot` bằng cách gộp thứ tự của người chấm A, B theo tổng vị trí; thứ tự dưới đây chỉ còn dùng để phá hoà
> giữa hai người. Ở hai bộ test, thứ tự dưới đây khớp barem 76%, người xếp 89–92%.

## Cách dùng

- **Giữ chấm mù:** tự xếp vào `thu_tu.cham_a` hoặc `thu_tu.cham_b` trước, rồi mới đọc file này. Đọc trước thì thứ tự của
  mình bị thứ tự dưới đây dẫn dắt.
- **Dùng làm điểm xuất phát:** đọc, sửa theo ý mình rồi mới điền. Khi đó ghi trong đề xuất (B2) là thứ tự tầng 3 có
  tham khảo bản mô phỏng, và độ khớp người chấm A–người chấm B không còn là độ đồng thuận độc lập.
- **Dùng như người xếp thứ ba:** đội không có tư vấn viên thật, nên có thể báo thêm "barem so với người trong nghề mô
  phỏng" cạnh số của người chấm A và B, ghi rõ nguồn. Không thay số của hai người.

## Cách nghĩ khi xếp

Người bán xe xếp cuộc gọi theo việc phải làm ngay và khả năng chốt, không theo tổng điểm:

1. **Việc gấp có hạn:** khách đủ điều kiện, muốn nhận xe trong vài ngày tới → gọi trước để kiểm xe có sẵn, làm hợp
   đồng, cọc, giải ngân. Chậm một ngày là khách mua chỗ khác có xe.
2. **Thương vụ đang hỏng nhưng gỡ được:** huỷ cọc vì ngân hàng chậm duyệt mà khách vẫn muốn đúng mẫu đó → gọi sớm, đưa
   sang ngân hàng liên kết của đại lý trước khi khách mua ở đại lý khác.
3. **Khách đang nóng:** vừa lái thử (24–48 giờ sau lái thử là lúc chốt dễ nhất), hỏi kỹ thủ tục, ngày giao, tiền góp
   mỗi tháng → đây là dấu hiệu sắp mua.
4. **Khách quen, khách được giới thiệu:** tin đại lý sẵn, chốt dễ hơn khách từ quảng cáo; chăm tốt còn giữ quan hệ với
   người giới thiệu.
5. **Khách đã cọc:** gọi theo việc còn lại. Sắp giao, còn giấy tờ, giải ngân thì gọi sớm; đã hẹn ngày giao, mọi thứ
   xong thì chỉ cần báo tiến độ, không gấp sáng mai.
6. **Khách nguội có hạn chót:** lái thử lâu rồi im lặng mà vẫn còn ngày dự kiến mua → gọi cứu, nhưng khả năng chốt thấp
   hơn khách đang nóng.
7. **Chỉ hỏi giá:** thường đang so giá; gọi sau, gửi báo giá và mời lái thử.
8. **Đổi ý, không nghe máy nhiều lần, đã xem tin mà không trả lời:** để cuối; tạm dừng gọi, đổi kênh sau.

## D-XH-01 (dev)

**Thứ tự: B > A > C > G > F > E > D**

| # | Khách | Vì sao |
|---|---|---|
| 1 | B · Anh Phúc | Muốn nhận xe trước 09/10, ngân hàng duyệt sáng nay, không cần lái thử: việc phải làm ngay (cách 1). Khách chạy dịch vụ cần xe để làm ăn, chậm là mất. |
| 2 | A · Anh Quang | Lái thử hôm qua cùng vợ, vợ ưng, đã hỏi tiền góp, hẹn thứ 7 qua cọc: đang trong 48 giờ sau lái thử. Gọi để giữ hẹn cọc, gửi bảng tính trả góp. |
| 3 | C · Chị Ngân | Huỷ cọc vì ngân hàng chưa duyệt, đang nộp chỗ khác: vẫn muốn mua (cách 2). |
| 4 | G · Chị Diệp | Khách cũ mua thêm, trả tiền mặt, tự quyết, muốn giữa tháng 11: chốt dễ (cách 4). Mời lái thử VF 3. |
| 5 | F · Anh Khải | Đã cọc, ngân hàng đã duyệt, đã hẹn giao 30/10: chỉ còn báo tiến độ xe về (cách 5). |
| 6 | E · Chị Thu | Mới hỏi giá qua Facebook, chưa đến showroom, "cuối năm mua": nuôi dần, mời đến xem xe. |
| 7 | D · Anh Vinh | Ba lần không nghe máy, Zalo đã xem không trả lời, lái thử từ đầu tháng 8: tạm dừng (cách 8). |

Chỗ người trong nghề có thể xếp khác: A–B (có người gọi A trước vì đang trong 48 giờ sau lái thử); F–G (có người gọi
khách đã cọc trước cho chắc).

## T-XH-01 (test, người chấm A duyệt)

**Thứ tự: A > C > E > B > F > D > G**

Ba giả thuyết của bộ:

- **A–B, độ mới của sự kiện:** A trước. Lái thử hôm qua là lúc chốt dễ nhất; B im lặng ba tuần sau lái thử là dấu hiệu
  nguội hoặc đã xem chỗ khác.
- **C–D, lý do huỷ cọc:** C trước, cách xa. Huỷ vì ngân hàng thì gỡ được; D đổi ý, nói chưa cần xe.
- **E–F, cách khách hỏi:** E trước. Hỏi thủ tục, ngày giao, tiền góp là dấu hiệu sắp mua; chỉ hỏi giá lăn bánh thường
  là đang so giá.

| # | Khách | Vì sao |
|---|---|---|
| 1 | A · Anh Hưng | Lái thử hôm qua cùng vợ, vợ rất ưng, vay 70% đã duyệt, muốn nhận xe trước 25/10 (cách 3). |
| 2 | C · Chị Thoa | Huỷ cọc vì ngân hàng chậm, đang nộp chỗ khác, vẫn muốn đúng VF 7 (cách 2). |
| 3 | E · Anh Thịnh | Hỏi kỹ thủ tục trả góp, ngày giao, tiền góp mỗi tháng; vay 80% đã báo; muốn trước 30/10. Mời lái thử ngay. |
| 4 | B · Anh Khánh | Đủ điều kiện, hạn 25/10 còn gần, nhưng im lặng ba tuần: gọi cứu (cách 6). |
| 5 | F · Anh Tài | Chỉ nhắn hỏi giá lăn bánh (cách 7); điều kiện vay và hạn giống E nên vẫn trên hai khách dưới. |
| 6 | D · Chị Uyên | Huỷ cọc vì đổi ý, chưa cần xe: nuôi dần. Đã lái thử, đã cọc nên vẫn hơn G. |
| 7 | G · Chị Mỹ | Hỏi giá ba tháng trước, ba lần gọi không nghe (cách 8). |

Chỗ người trong nghề có thể xếp khác: E–B (có người gọi B trước vì hạn 25/10 gần hơn và đã lái thử cùng vợ).

## T-XH-02 (test, người chấm B duyệt)

**Thứ tự: A > G > E > F > B > C > D**

Ba giả thuyết của bộ:

- **A–B, mua chạy dịch vụ gấp so với gia đình đã lái thử:** A trước, cách xa. A đủ tiền, tự quyết, muốn xe trong 10
  ngày (cách 1); B đã lái thử nhưng tháng 12 mới lấy.
- **C–D, nguồn khách:** C trước. Khách được khách cũ giới thiệu tin đại lý hơn, chốt dễ hơn (cách 4).
- **E–F, có tiền vẫn vay:** E trước, nhưng **mức chắc thấp**. Lý do nghiêng về E: vay cần làm hồ sơ sớm cho kịp 30/11,
  đại lý có thêm hoa hồng ngân hàng và bảo hiểm khi khách vay, và một bản phỏng vấn coi có tiền vẫn vay là dấu hiệu khách
  tính toán, nghiêng về mua. Nhiều người bán sẽ xếp F trước vì tiền mặt nhanh, ít rủi ro.

| # | Khách | Vì sao |
|---|---|---|
| 1 | A · Anh Lâm | Chạy dịch vụ, vay 80% đã duyệt, tự quyết, muốn xe trước 14/10, không cần lái thử (cách 1). |
| 2 | G · Anh Kiên | Đã cọc, giao trước 20/10: còn giấy tờ, lịch giao cần chốt trong hai tuần (cách 5). |
| 3 | E · Chị Duyên | Đã lái thử VF 7, tự quyết, muốn trước 30/11; chọn vay 50% nên cần bắt đầu hồ sơ sớm. |
| 4 | F · Chị Đào | Đã lái thử VF 7, tự quyết, trả tiền mặt, muốn trước 30/11. |
| 5 | B · Anh Nghĩa | Lái thử tuần trước, khá ưng, vay 80% đã duyệt, nhưng đầu tháng 12 mới lấy. |
| 6 | C · Anh Phát | Anh trai giới thiệu, tiền mặt, VF 8; vợ cùng quyết nhưng chưa xem xe: mời hai vợ chồng đến lái thử. |
| 7 | D · Anh Quý | Như C nhưng đến từ quảng cáo. |

Chỗ người trong nghề có thể xếp khác: A–G (có người gọi khách đã cọc trước để giữ chắc), E–F (đã nói ở trên), B–C (khách
được giới thiệu nên được gọi sớm vì quan hệ với khách cũ).

## So với barem v0 — đọc sau khi đã tự xếp

So theo cặp như `tools/xep_hang.py` (cặp barem bằng điểm không tính). Ngưỡng `goals.md`: ≥ 80%.

| Bộ | Khớp theo cặp | Cặp barem bằng điểm | Điểm barem (cao → thấp) |
|---|---|---|---|
| D-XH-01 | 12/21 (57%) | — | F 100 · A 71 · B 52 · D 50 · G 40 · C 30 · E 10 |
| T-XH-01 | 14/18 (78%) | A–B, C–D, E–F | A 71 · B 71 · E 44 · F 44 · C 30 · D 30 · G 0 |
| T-XH-02 | 14/19 (74%) | B–E, C–D | G 100 · F 65 · B 62 · E 62 · A 44 · C 20 · D 20 |

Chỗ lệch đáng đem ra buổi gán nhãn. Đây là chất liệu để bàn, không phải đề xuất đổi barem: đổi trọng số cần nguồn và PO
duyệt (`AGENTS.md`).

1. **Khách đã cọc chạm trần 100, luôn đứng đầu** (D-XH-01 F, T-XH-02 G). Với câu hỏi "gọi ai trước", khách đã hẹn
   ngày giao không gấp bằng khách sắp chốt.
2. **Lái thử +25 lấn độ gấp:** khách chạy dịch vụ đủ tiền, muốn xe trong 10 ngày nhưng không lái thử (T-XH-02 A,
   44 điểm) đứng dưới khách đã lái thử mà tháng 12 mới lấy (B, 62).
3. **Barem không có độ mới:** lái thử ba tuần trước rồi im lặng (T-XH-01 B) bằng điểm lái thử hôm qua (A). Lái thử từ
   tháng 8 và ba lần không nghe máy (D-XH-01 D) vẫn 50 điểm warm, trên khách huỷ cọc vì ngân hàng (C, 30). Đây là
   quyết định có chủ ý: ADR-006 bỏ trừ điểm theo thời gian (để khách không bị phạt vì tư vấn viên chưa gọi), độ mới là
   cờ riêng; ADR-022 bác lại lần nữa. Đem ra bàn thì bàn cách hiện cờ độ mới cạnh điểm, dẫn lại hai ADR này.
4. **Huỷ cọc trừ như nhau bất kể lý do** (T-XH-01 C–D bằng điểm).
5. **Cách khách hỏi và nguồn khách không có trong barem** (T-XH-01 E–F, T-XH-02 C–D bằng điểm): hai giả thuyết này
   không đo được bằng các trường hiện có. Lý do huỷ cọc, nguồn khách, cách khách hỏi đều là trường mới; ADR-022 để mọi
   thay đổi cấu trúc barem cho future work.
