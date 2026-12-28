# Bảng khách mock để chọn khi viết case

Sinh tự động từ DB local bằng `tools/khach_mock.py`; điểm, hạng tính bằng barem v0 ở ngày 04/10/2026. Khách giả, không có kênh liên lạc. Mốc chỉ tính chu kỳ hiện tại (sau lần mua gần nhất).

DB seed với ngày cố định 04/10/2026 bằng `tools/seed_co_dinh.py`; seed ngày khác thì mọi ngày trong bảng dịch theo.

Gợi ý chọn: tầng 1 dùng khách đang hiện; ghi vào trường còn trống thì chọn khách có cột cuối ghi trường đó; "trường đã có giá trị" (cũ → mới) thì chọn khách đã có; tra cứu chọn khách nhiều ghi chú; trùng tên chọn dòng có ⚠. Hai khách ẩn và hai khách invalid dùng cho tình huống ẩn, hiện lại, trùng.

| Mã | Tên gọi | Trạng thái | Điểm, hạng | Tài chính | Người cùng quyết | Ngày mua | Mẫu xe | Mốc | Ghi chú | Ký tự tóm tắt | Trường trống |
|---|---|---|---|---|---|---|---|---|---|---|---|
| #1 | Anh Nam | hiện | 17 cold | — | có, đã tham gia | — | VF 3, VF 5 | liên lạc (nghe) 12/05; liên lạc (nghe) 26/05; liên lạc (nghe) 03/06 | 7 | 584 | tài chính, ngày mua |
| #2 | Chị Ngọc | hiện | 29 cold | đủ nếu vay | tự quyết | 03/11/2026 | VF 7, VF 8 | liên lạc (nghe) 12/05; liên lạc (nghe) 14/05; … 4 mốc …; liên lạc (không nghe) 25/05 | 13 (1 ảnh) | 403 | — |
| #3 | Anh Quân | hiện | 40 warm | đủ tiền mặt | tự quyết | 12/11/2026 | VF 8 | liên lạc (nghe) 26/05; liên lạc (nghe) 30/09 | 6 | 478 | — |
| #4 | Anh Thành | hiện | 32 cold | đủ nếu vay | tự quyết | 20/12/2026 | VF 6, VF 5 | liên lạc (nghe) 23/05; liên lạc (nghe) 19/06; liên lạc (nghe) 25/09 | 9 (1 ảnh) | 578 | — |
| #5 | Chị Phương | hiện | 0 cold | — | — | 12/02/2027 | VF 7 | liên lạc (nghe) 02/06; liên lạc (nghe) 21/06; liên lạc (nghe) 09/08; liên lạc (từ chối) 04/10 | 7 (1 ảnh) | 298 | tài chính, người cùng quyết |
| #6 | Chị Yến | hiện | 72 hot | đủ nếu vay | — | 14/01/2027 | VF 3, VF 2 | liên lạc (nghe) 17/07; lái thử 21/07; cọc 27/07; liên lạc (nghe) 04/10 | 8 | 556 | người cùng quyết |
| #7 | Chị Hà ⚠ trùng tên | hiện | 77 hot | — | có, đã tham gia | — | VF 7 | liên lạc (nghe) 06/06; liên lạc (nghe) 11/06; … 4 mốc …; liên lạc (không nghe) 27/06 | 10 (1 ảnh) | 518 | tài chính, ngày mua |
| #8 | Chị Trang | hiện | 7 cold | đủ nếu vay | có, chưa tham gia | — | — | liên lạc (nghe) 20/06 | 3 | 300 | ngày mua |
| #9 | Anh Việt | hiện | 15 cold | — | tự quyết | 09/03/2027 | VF 9, VF Wild | liên lạc (nghe) 02/08; liên lạc (nghe) 14/08; liên lạc (nghe) 15/08; liên lạc (nghe) 26/09 | 9 (1 ảnh) | 566 | tài chính |
| #10 | Anh Long | hiện | 65 warm | — | có, chưa tham gia | 13/11/2026 | VF 3 | liên lạc (nghe) 13/07; liên lạc (nghe) 29/09; lái thử 01/10; cọc 03/10 | 8 | 581 | tài chính |
| #11 | Chị Nhung | hiện | 72 hot | đủ nếu vay | có, chưa tham gia | — | VF 2 | liên lạc (nghe) 09/07; liên lạc (nghe) 12/07; … 3 mốc …; cọc 03/10 | 9 | 333 | ngày mua |
| #12 | Anh Minh ⚠ trùng tên | hiện | 20 cold | chưa đủ | có, chưa tham gia | 04/04/2027 | VF 3 | liên lạc (nghe) 18/07; lái thử 21/07; liên lạc (nghe) 23/07; liên lạc (không nghe) 03/10 | 9 (1 ảnh) | 541 | — |
| #13 | Chị Hương | hiện | 49 warm | đủ tiền mặt | có, đã tham gia | 22/10/2026 | VF 8 | liên lạc (nghe) 27/07; liên lạc (nghe) 13/08; liên lạc (nghe) 30/09; liên lạc (nghe) 04/10 | 9 (1 ảnh) | 448 | — |
| #14 | Anh Toàn | hiện | 95 hot | đủ tiền mặt | tự quyết | 21/12/2026 | VF 7 | liên lạc (nghe) 29/07; liên lạc (nghe) 06/09; lái thử 10/09; cọc 11/09 | 9 (1 ảnh) | 264 | — |
| #15 | Anh Đạt | hiện | 71 hot | đủ nếu vay | có, đã tham gia | 12/10/2026 | VF 5 | liên lạc (nghe) 22/09; lái thử 26/09 | 8 (1 ảnh) | 570 | — |
| #16 | Chị Giang | hiện | 34 cold | đủ nếu vay | có, đã tham gia | — | VF 2 | liên lạc (nghe) 28/08; liên lạc (nghe) 12/09; liên lạc (nghe) 17/09 | 7 (1 ảnh) | 492 | ngày mua |
| #17 | Anh Đức | hiện | 67 warm | chưa đủ | có, đã tham gia | — | VF 6 | liên lạc (nghe) 06/09; liên lạc (nghe) 11/09; … 2 mốc …; cọc 24/09 | 8 | 350 | ngày mua |
| #18 | Anh Khoa | hiện | 25 cold | — | tự quyết | 28/12/2026 | VF Wild | liên lạc (nghe) 08/09; liên lạc (nghe) 19/09 | 5 | 372 | tài chính |
| #19 | Chị Hoa | hiện | 41 warm | đủ nếu vay | có, đã tham gia | 23/10/2026 | VF 6, VF 5 | liên lạc (nghe) 28/08; liên lạc (nghe) 01/09; liên lạc (nghe) 09/09 | 9 (1 ảnh) | 540 | — |
| #20 | Chị Hà ⚠ trùng tên | hiện | 24 cold | đủ nếu vay | — | 21/10/2026 | VF 9 | liên lạc (nghe) 26/08; liên lạc (nghe) 30/08; … 2 mốc …; liên lạc (không nghe) 03/10 | 8 | 442 | người cùng quyết |
| #21 | Anh Dũng | hiện | 40 warm | — | tự quyết | — | VF 5, VF 6 | liên lạc (nghe) 03/09; liên lạc (nghe) 14/09; lái thử 16/09 | 7 (1 ảnh) | 403 | tài chính, ngày mua |
| #22 | Anh Tùng | hiện | 22 cold | đủ nếu vay | — | 04/05/2027 | VF 6 | liên lạc (nghe) 28/08; liên lạc (nghe) 29/08; liên lạc (nghe) 19/09; liên lạc (không nghe) 04/10 | 7 | 369 | người cùng quyết |
| #23 | Anh Minh ⚠ trùng tên | hiện | 42 warm | đủ nếu vay | có, chưa tham gia | 30/11/2026 | VF 5, VF 6 | liên lạc (nghe) 18/09; liên lạc (nghe) 20/09; lái thử 21/09; liên lạc (nghe) 02/10 | 9 | 470 | — |
| #24 | Chị Linh | hiện | 22 cold | — | có, đã tham gia | — | VF 5 | liên lạc (nghe) 11/09; liên lạc (nghe) 14/09; liên lạc (nghe) 15/09; liên lạc (nghe) 18/09 | 6 | 250 | tài chính, ngày mua |
| #25 | Anh Tuấn | hiện | 32 cold | chưa đủ | có, đã tham gia | — | VF 3, VF 5 | liên lạc (nghe) 20/09; lái thử 04/10 | 6 | 435 | ngày mua |
| #26 | Chị Mai | hiện | 10 cold | — | — | 19/03/2027 | VF 7 | liên lạc (nghe) 05/09; liên lạc (nghe) 08/09; liên lạc (nghe) 09/09; liên lạc (nghe) 26/09 | 6 | 276 | tài chính, người cùng quyết |
| #27 | Anh Hiếu | hiện | 40 warm | chưa đủ | tự quyết | 18/12/2026 | VF 6 | liên lạc (nghe) 18/09; liên lạc (nghe) 19/09; lái thử 19/09; liên lạc (nghe) 23/09 | 9 (1 ảnh) | 463 | — |
| #28 | Anh Phong | ẩn | 34 cold | đủ nếu vay | có, đã tham gia | — | VF 7 | liên lạc (nghe) 10/09; liên lạc (nghe) 17/09; liên lạc (nghe) 21/09; liên lạc (nghe) 24/09 | 7 | 483 | ngày mua |
| #29 | Anh Hải ⚠ trùng tên | hiện | 50 warm | đủ tiền mặt | có, chưa tham gia | 06/11/2026 | VF 5 | liên lạc (nghe) 14/09; liên lạc (nghe) 27/09; … 2 mốc …; liên lạc (nghe) 02/10 | 10 (1 ảnh) | 541 | — |
| #30 | Anh Trung | hiện | 32 cold | đủ tiền mặt | có, đã tham gia | — | VF 9, VF Wild | liên lạc (nghe) 22/09; liên lạc (nghe) 23/09 | 6 | 446 | ngày mua |
| #31 | Anh Bình | hiện | 10 cold | — | tự quyết | — | — | liên lạc (nghe) 19/09 | 2 | 234 | tài chính, ngày mua |
| #32 | Anh Thắng | ẩn | 0 cold | — | có, chưa tham gia | 21/02/2027 | VF 5, VF 3 | — | 4 | 430 | tài chính |
| #33 | Chị Lan | hiện | 40 warm | — | tự quyết | 11/10/2026 | VF 5 | — | 3 | 296 | tài chính |
| #34 | Anh Huy | hiện | 17 cold | — | có, đã tham gia | 28/12/2026 | — | liên lạc (nghe) 27/09; liên lạc (nghe) 29/09; liên lạc (nghe) 30/09 | 7 (1 ảnh) | 546 | tài chính |
| #35 | Chị Thảo | hiện | 29 cold | đủ nếu vay | có, chưa tham gia | 24/10/2026 | VF 3 | — | 4 | 404 | — |
| #36 | Anh Linh | hiện | 25 cold | đủ tiền mặt | — | — | VF 9 | — | 2 | 255 | người cùng quyết, ngày mua |
| #37 | Chị Vân | hiện | 46 warm | đủ nếu vay | có, đã tham gia | 26/10/2026 | VF 6 | — | 4 | 366 | — |
| #38 | Chị Bình | hiện | 0 cold | chưa đủ | — | — | VF Wild | — | 2 | 267 | người cùng quyết, ngày mua |
| #39 | Anh Hải ⚠ trùng tên | invalid | 0 cold | — | — | — | — | — | 0 | 0 | tài chính, người cùng quyết, ngày mua |
| #40 | Test | invalid | 0 cold | — | — | — | — | — | 0 | 0 | tài chính, người cùng quyết, ngày mua |
