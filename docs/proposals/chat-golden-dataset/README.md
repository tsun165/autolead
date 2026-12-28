# Golden dataset cho chat agent

Bộ case có nhãn để đo chat agent của AutoLead, kèm runner và script báo cáo. Khách đều là khách giả. Kết quả mới nhất:
`eval/results/2026-10-17-test-k3-gpt-oss.md`; ý nghĩa từng chỉ số: `docs/testing.md` mục 2.3.

| File | Nội dung |
|---|---|
| `test.yaml` | 41 ô test, chỉ chạy để lấy số báo cáo, không dùng để chỉnh prompt hay chọn model |
| `dev.yaml`, `dev-bo-sung.yaml` | 15 + 20 ô dev, dùng khi sửa agent và so model (cùng `eval/cases/agent.yaml`) |
| `xep-hang/` | 3 bộ 7 khách để so thứ tự barem với thứ tự người xếp (`cham_a`, `cham_b`, `chot`) |
| `khach-mock.md` | Danh sách khách mock mà case nhắc tới |
| `tools/` | Runner (`run_golden.py`), kiểm định dạng (`kiem_case.py`), báo cáo (`report.py`), judge (`judge_llm.py`), xếp hạng (`xep_hang.py`) |

Trong case: `finalize x.y`, `hop-nhan.md`, "góp ý A3", "luật 1 / 2" trỏ tới ghi chú nội bộ của nhóm, không công khai.

## Lệnh

Chạy từ gốc repo, DB dựng theo `README.md` ở gốc. `seed_co_dinh.py` **xoá sạch DB local** rồi nạp lại.

```bash
export PYTHONPATH="$PWD" PYTHONIOENCODING=utf-8
export DATABASE_URL=postgresql+psycopg://p102:p102dev@localhost:5433/p102
G=docs/proposals/chat-golden-dataset
python $G/tools/seed_co_dinh.py                          # ngày cố định 04/10
python $G/tools/kiem_case.py $G/test.yaml $G/dev.yaml    # kiểm định dạng, không gọi LLM
python $G/tools/run_golden.py --cases $G/dev.yaml --k 1 --out $G/ket-qua/dev-k1
(cd $G/tools && python report.py --cases ../dev.yaml --run gpt-oss=../ket-qua/dev-k1 --out ../ket-qua/dev-k1-chi-so.md)
python $G/tools/xep_hang.py $G/xep-hang/D-XH-01.yaml     # không cần DB
```

## So model công bằng (09/10)

Khi so model:

- **Chấm theo kết quả.** Dùng "Lượt đạt theo kết quả" và "pass^k theo kết quả" của `report.py` (luật ở
  `tools/cham_ket_qua.py`): chỉ tính điều tư vấn viên thấy và trạng thái DB; tool đọc phải đúng tham số; không gọi tool
  ghi ngoài đáp án. Chuỗi tool đúng thứ tự, tham số tool ghi (khi DB đã kiểm kết quả) và `no_args` chỉ để chẩn đoán.
  `args` gộp mọi lời gọi của một tool. Số "cả đường đi" vẫn báo bên cạnh.
- **F1 và hành vi chưa có nhãn (13/10).** Đáp án `args` chỉ liệt kê cặp bắt buộc, nên `report.py` báo hai số F1: cách
  cũ (mọi cặp ngoài đáp án tính là sai: cận dưới của precision) và "trường có đáp án" (chỉ sai khi trường có trong
  đáp án mà khác giá trị, hoặc bị `no_args` cấm: cận trên). Bảng "Cặp sai và cặp ngoài đáp án", dòng "Mốc thêm ngoài
  đáp án" và "Nút ở tin không có nhãn" liệt kê hành vi chưa phép kiểm nào bắt, tính như nhau cho mọi model. Đọc các
  dòng này trước khi kết luận; muốn bịt thì bổ sung nhãn theo spec cho mọi case, không chỉ chỗ một model trượt. Ô ở
  `dev-bo-sung.yaml` chạy cùng lượt nhưng báo số riêng với 31 cách nói gốc. Từng chỉ số đo gì, tính thế nào, vì sao
  chọn: `docs/testing.md` mục 2.3.
- **Cùng điều kiện.** Cùng tập dev (`dev.yaml` và `eval/cases/agent.yaml`), DB seed 04/10 (`seed_co_dinh.py`), cache
  JSON tắt, nhiệt độ 0, cùng k; mỗi model chạy cả hai vai, hoặc ghi rõ cấu hình ghép. Hai model chênh nhau vài lượt
  thì chạy k = 3 rồi mới kết luận (k = 1 trên 31 lượt chỉ thấy chênh lớn).
- **Cùng khung giờ.** Độ trễ FPT đổi theo giờ: chạy các model liền nhau, ghi giờ chạy; model nào có p95 bất thường thì
  chạy lại vào giờ khác. Lượt lỗi do nhà cung cấp (429, 5xx; bảng guardrail có `llm_down`) thì chạy lại; chậm quá
  30 giây vẫn tính, vì đó là chất lượng thật so với ngưỡng p95.
- **Không chạy `test.yaml` để chọn model**.
- **Thiên lệch còn lại, bộ dữ liệu không sửa được:** prompt và chốt chặn được chỉnh trên gpt-oss (commit `c27ce58`,
  `da38003`); D-HT-02, D-TK-02 được viết lại sau lần chạy gpt-oss. Số so trả lời câu "model nào hợp hệ thống hiện tại
  nhất"; ghi rõ điều này khi báo cáo.
- **Key.** Key FPT ở `FPT_API_KEY`, key OpenAI ở `OPENAI_API_KEY`; runner dừng ngay nếu thiếu key của model đang
  chạy. API OpenAI không có `gpt-oss-120b` (404), nên gpt-oss chỉ chạy qua FPT.

```bash
for m in fpt:gpt-oss-120b fpt:DeepSeek-V4-Flash openai:gpt-4o openai:gpt-4o-mini; do
  n=${m#*:}
  LLM_AGENT_CHAIN=$m LLM_JSON_CHAIN=$m CALL_LOG=$G/ket-qua/so-model-$n-calls.jsonl \
    python $G/tools/run_golden.py --cases $G/dev.yaml eval/cases/agent.yaml --k 1 --out $G/ket-qua/so-model-$n
done
(cd $G/tools && python report.py --cases ../dev.yaml ../../../../eval/cases/agent.yaml \
  --run gpt-oss=../ket-qua/so-model-gpt-oss-120b --run deepseek=../ket-qua/so-model-DeepSeek-V4-Flash \
  --run gpt-4o=../ket-qua/so-model-gpt-4o --run gpt-4o-mini=../ket-qua/so-model-gpt-4o-mini \
  --out ../ket-qua/so-model.md)
```

## Quy tắc

- Người viết tình huống và đáp án; LLM chỉ viết câu theo tình huống. Nhãn viết từ spec trước khi chạy hệ thống.
- Tập test giữ riêng, khoá sau khi duyệt (ADR-007). Không dùng tên hay SĐT thật.

## Giới hạn

- Tập nhỏ, chỉ đủ thấy lỗi lớn. Người gán nhãn là thành viên đội, chưa phải tư vấn viên thật (ADR-007, ADR-009).
