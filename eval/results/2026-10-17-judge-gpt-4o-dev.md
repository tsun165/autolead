# Judge gpt-4o (RAGAS) trên tập dev golden (17/10/2026)

> Lần đầu có số Faithfulness và Response Relevancy (nhóm C của bảng lõi, `docs/testing.md` mục 2.3). Judge theo ADR-051:
> `openai:gpt-4o`, chỉ dùng để chấm agent gpt-oss. Claude chạy theo lời PO ngày 17/10. Số **dev**, không chạy `test.yaml`.

## 1. Cách chạy

| | |
|---|---|
| Tập | `dev.yaml` + `eval/cases/agent.yaml` + `dev-bo-sung.yaml` (có thêm 7 ô D-DS từ 17/10) = 50 cách nói × 3 = 150 lượt |
| Agent | `fpt:gpt-oss-120b` cả hai vai, `develop` tại `a8352a3` (sau #140), `CHAT_LEAD_SENTENCE` tắt |
| Điều kiện | k = 3, DB seed cố định 04/10 (`seed_co_dinh.py`), cache JSON tắt; runner chạy 12 phút |
| Judge | `docs/proposals/chat-golden-dataset/tools/judge_llm.py`, `LLM_JUDGE_CHAIN=openai:gpt-4o`, embedding `text-embedding-3-small` |
| Chi phí | agent $0,222 · judge bản 1 $0,220, bản 2 $0,228 (172 lời gọi gpt-4o mỗi lần) · bộ kiểm $0,018 |
| Kết quả thô | `docs/proposals/chat-golden-dataset/ket-qua/judge-dev-1710-k3*` (ngoài git); bảng đầy đủ `judge-dev-1710-k3-chi-so.md` |

**Cách chấm** (theo bài RAGAS, tự viết prompt, không dùng gói `ragas`):

- **Faithfulness**: lời gọi 1 tách câu thành mệnh đề (không thấy ngữ cảnh); lời gọi 2 xét từng mệnh đề có suy ra được từ
  ngữ cảnh không. Điểm = mệnh đề có căn cứ / tổng. Câu trả lời tra cứu: ngữ cảnh là RAW của khách (đúng dạng
  `ask_about_lead` đưa cho LLM). Dòng tóm tắt mới: ngữ cảnh là tin vừa gõ, ngày hôm đó, tóm tắt cũ.
- **Response Relevancy** (chỉ câu trả lời tra cứu): judge sinh 3 câu hỏi từ câu trả lời; điểm = cosine trung bình với câu
  hỏi gốc; câu lảng tránh = 0.
- **Bản 2 (17/10, chiều)** — sửa prompt sau khi đọc lại bản 1: diễn đạt lại hay gộp ý từ ngữ cảnh (kể cả lời tư vấn
  viên) tính là có căn cứ; thêm ý ngoài ngữ cảnh, hoặc gán lời của người này cho người khác, thì không; dòng tóm tắt
  không chủ ngữ hiểu là nói về khách. Chấm lại **toàn bộ** câu (không sửa tay riêng câu nào), cùng kết quả agent.
- Bộ kiểm trước khi chạy bản 2 (5 câu đã biết đáp án): câu bịa 2/3 ý → 33% · C07 "băn khoăn cách lắp đặt" → 0 ·
  D-MH-01 "vợ là người quyết định cuối cùng" → 0 · D-GV-01 "đã lái thử cùng chồng" → 1 (bản 1 chấm 0 vì tách thành
  "Tôi…") · D-TC-01 "giá lăn bánh (tổng chi phí, gồm thuế, phí, biển số)" → vẫn 0. Không sửa prompt thêm để ép
  D-TC-01 lên 1: đó là cách đọc của người chấm, và ý này phải ghép hai câu của hai người mới ra.

## 2. Kết quả

**Số dùng tạm: trung bình hai lần chấm** (PO chốt 17/10). Hai lần chấm cùng một kết quả agent, chỉ khác prompt judge
(bản 1, bản 2). Lấy trung bình để một lần chấm lệch không quyết định con số.

| Chỉ số | Ngưỡng | Bản 1 | Bản 2 | **Trung bình 2 lần (số dùng)** |
|---|---|---|---|---|
| Faithfulness — câu trả lời tra cứu | 100% | 72% · 2/6 câu đủ căn cứ | 69% · 2/6 câu | **71%** · 2/6 câu đủ căn cứ ✗ |
| Faithfulness — dòng tóm tắt mới | chưa đặt | 93% · 66/77 lượt | 91% · 65/77 lượt | **92%** · 65,5/77 lượt |
| Response Relevancy — câu trả lời tra cứu | chưa đặt | 0,50 | 0,48 | **0,49** (6 câu) |
| Citation exact-match (code, để đối chiếu) | 100% | 100% (6/6) | 100% (6/6) | 100% (6/6) |

Hai lần chỉ khác nhau ở cách tách mệnh đề, kết luận cho từng ý giống nhau. Câu trả lời tra cứu chỉ đổi điểm ở một câu
(D-TC-01 lượt 3: bản 1 tách phần trong ngoặc thành 2 mệnh đề, bản 2 tách thành 4; cả hai đều chấm 0 phần đó), nên 72% →
69%. Số ổn định hơn để báo cáo là **2/6 câu đủ căn cứ**.

### 2.1 Vì sao Faithfulness tra cứu thấp

1. **Agent viết thêm ngoài ghi chép** (lỗi thật, ở prompt `ANSWER_SYSTEM`, `src/agents/chat/reads.py`):
   - D-TC-01: thêm phần giải thích "(tổng chi phí mua xe, gồm thuế, phí, biển số)". RAW chỉ có khách hỏi "hết bao nhiêu
     tất cả" và tư vấn viên nói "tính đủ thuế phí, biển số"; muốn ra ý này phải ghép hai câu của hai người.
   - C07: viết chị Hương "băn khoăn cách lắp đặt", trong khi "lắp sạc tại chỗ đỗ" là lời tư vấn viên. Agent gán lời tư
     vấn viên thành băn khoăn của khách.
   - Trích dẫn vẫn đúng 100%: phép kiểm bằng code chỉ xem trích dẫn có trong RAW, không xem câu trả lời.
2. **Mẫu quá nhỏ**: 6 câu, chỉ từ 2 case (D-TC-01, C07) × 3 lượt. Mỗi câu chỉ 2–6 mệnh đề, nên một mệnh đề sai là câu
   đó xuống 50–67%, và trung bình 6 câu rơi theo.
3. **Điểm phụ thuộc cách judge tách mệnh đề**: cùng một câu, tách thành 4 hay 6 mệnh đề thì điểm khác nhau (50% hay 33%),
   dù kết luận cho từng ý không đổi.

### 2.2 Đọc các số khác

- **Tóm tắt thiếu căn cứ ở 11–12 lượt**, đa số suy diễn quá câu gõ: "vợ là người quyết định cuối cùng" (gõ: cần bàn với
  vợ), "muốn mua VF 7" (gõ: hỏi VF 7), "muốn biết cách thanh toán", "trong 1 tuần" (gõ: tuần sau), "khách rất ưng VF 5"
  (gõ: vợ ưng — bản 2 mới bắt được).
- **Judge cũng dao động**: giữa hai lần chấm, vài lượt tóm tắt đổi điểm cả hai chiều (vd. D-HT-02 lượt 0 từ 60% lên
  100%, D-HT-01 từ 100% xuống 50%). Chênh 1–2 điểm % giữa hai lần chạy chưa nói lên gì.
- **Response Relevancy chỉ nên đọc tương đối**: cosine của embedding trên câu tiếng Việt ngắn thấp sẵn (câu đúng ý nhất
  của C07 chỉ được 0,72). Dùng để so giữa các lần chạy, không đặt ngưỡng từ số này.

### 2.3 Hướng cải thiện (future work)

| # | Việc | Nhằm sửa | Ghi chú |
|---|---|---|---|
| 1 | Sửa `ANSWER_SYSTEM`: chỉ nêu điều ghi chép nói, không giải thích thêm; lời tư vấn viên không phải ý của khách | Lỗi thật (2.1 mục 1) | Prompt sản phẩm: PO chốt trước. Chạy lại D-TC-01, C07 với k = 5 rồi chấm judge |
| 2 | Thêm case tra cứu (≥ 10 câu hỏi khác nhau, nhiều khách) vào dev | Mẫu nhỏ (2.1 mục 2) | Việc "Case tra cứu: bàn sau" ở tài liệu nội bộ |
| 3 | Giữ cố định danh sách mệnh đề giữa các lần chấm (lưu kết quả bước tách, chỉ chạy lại bước xét căn cứ) | Điểm đổi theo cách tách (2.1 mục 3) | Khi đó so hai lần chạy agent mới công bằng |
| 4 | Chấm ≥ 3 lần và lấy trung bình, hoặc báo kèm "câu đủ căn cứ" cạnh điểm trung bình | Judge dao động (2.2) | Tốn ~$0,22 mỗi lần chấm với tập dev hiện tại |
| 5 | Judge khác nhà với agent (vd. GLM qua FPT) khi có | Thiên vị cùng nhà OpenAI (ADR-051) | Chỉ đổi `LLM_JUDGE_CHAIN` |
| 6 | Response Relevancy: embedding đa ngữ tốt hơn cho tiếng Việt, hoặc để judge chấm thang 1–5 | Cosine thấp sẵn (2.2) | Đến lúc đó mới đặt ngưỡng |
| 7 | Prompt tóm tắt chặn suy diễn ("hỏi" ≠ "muốn mua", "bàn với vợ" ≠ "vợ quyết định") | Tóm tắt thiếu căn cứ (2.2) | Hướng A2 của golden; chạy lại các ô cùng nhóm |

## 3. Phát hiện ngoài judge (cần xử lý trước deploy)

So với lượt "trước" 16/10 (`caf2a86`, 42 cách nói; lượt 17/10 có thêm 8 cách nói D-DS):

| Chỉ số | 16/10 | 17/10 |
|---|---|---|
| Lượt đạt theo kết quả | 93% (117/126) | 87% (131/150) |
| Clarification rate | 90% (19/21) | **52% (11/21)** ✗ |
| pass^k theo kết quả | 86% (36/42) | 84% (42/50) |
| Latency p95 | 8,1 s | 7,2 s |

- **Trùng tên mất nút chọn khách**: C05 (hai khách tên Anh Minh) 3/3 → 0/3, D-HL-02 4/6 → 0/6. Agent gọi `find_leads`
  rồi chỉ trả thông báo chung `which_lead` ("Bạn đang nói về khách nào?"), không hiện khối `choose` với hai khách: nút
  chọn chỉ hiện khi model gọi tiếp `record_note` / `ask_about_lead` (guard của tool). **Đã sửa** ở nhánh
  `fix/same_name_choose`: model hỏi lại bằng chữ sau khi `find_leads` thấy trùng tên thì được thử lại một lần (cùng kiểu
  RETRY của #140). Chạy lại cả dev k = 3: Clarification 100% (21/21), C05 3/3, D-HL-02 6/6, lượt đạt theo kết quả 93%
  (140/150), pass^k 90% (45/50); bước thử lại chỉ bật ở C05, D-HL-02.
- D-TK-02 (`color: "red"` thay vì "đỏ"): 0/3 ở lượt sáng, 3/3 ở lượt chiều — dao động của model.
- **D-KD-01 trượt 0/5 từ chiều 17/10, cả trên code gốc `a8352a3`** (sáng cùng ngày 3/3): gpt-oss đọc câu không dấu
  "chi Thao #35 hom nay da qua lai thu VF 3" thành liên lạc, không ra mốc lái thử. Không do code đổi; cần xem riêng
  (câu không dấu, A2.7).
- 7 ô D-DS mới: 24/24 lượt đạt theo kết quả.
