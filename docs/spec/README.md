# Đặc tả sản phẩm

> Trạng thái: **nháp — đã chốt hướng và phạm vi (cập nhật 2026-10-02).** Còn câu hỏi mở ở `open-questions.md`.
> Chỉ ghi *cái gì* và *vì sao*, không ghi cách làm (cách làm ở `ARCHITECTURE.md`,
> lý do chọn ở `docs/decisions/`).

**Tóm tắt:** **AutoLead** — web app cho tư vấn viên đại lý xe điện — danh sách lead chấm điểm hot/warm/cold
có giải thích, cộng chat với agent để thêm, cập nhật, tra cứu lead bằng lời tự nhiên.
Lõi chấm điểm lai (rule + LLM chỉnh có giới hạn), barem có phiên bản do hãng sở hữu.
Lead luôn mở, dữ liệu chỉ thêm không xoá, mọi trích xuất trỏ về nguồn gốc.

## Bản đồ

| Cần gì | File | Mục cũ |
|---|---|---|
| Vấn đề, tầm nhìn, bối cảnh, persona | `problem.md` | §1, §2 |
| Mục tiêu và chỉ số | `goals.md` | §3 |
| Non-goals, bảng MoSCoW | `scope.md` | §4, §6 |
| User stories và acceptance criteria | `user-stories.md` | §5 |
| Khuôn dạng trả lời, phiên chat, quy tắc ghi, hồ sơ ngoài lề | `chat.md` | §6 (phần chat) |
| Yêu cầu phi chức năng | `nfr.md` | §7 |
| Câu hỏi mở, điểm yếu đã biết, bộ trường MVP | `open-questions.md` | §8 |

Thêm hay đổi file trong thư mục này thì cập nhật bảng trên.
