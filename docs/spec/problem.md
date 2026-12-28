# Vấn đề và persona

## 1. Vấn đề

**Đề VFO2O-02 (AI20K Cohort 4), ghi ý:** lead mua xe "Xe X" đổ về từ nhiều kênh
(website, form, fanpage, hotline, sự kiện), chất lượng rất khác nhau. Sales xử lý
theo cảm tính: lead nóng bị bỏ lỡ, lead rác ngốn thời gian. Đề yêu cầu agent gom
lead, làm giàu, chấm điểm hot/warm/cold có giải thích, đề xuất hành động, phân bổ
tư vấn viên, nhắc lịch và soạn nội dung liên hệ. Ràng buộc: HITL duyệt phân bổ và
nội dung trước khi gửi · giải thích được điểm · tối thiểu hoá dữ liệu cá nhân ·
tránh phân biệt đối xử · kiểm soát chi phí xử lý hàng loạt.

**Hướng của đội:** chỉ làm sâu **một** việc — chấm điểm lead đúng và giải thích
được — kèm quản trị dữ liệu lead qua chat với agent.

**Tầm nhìn (ADR-008):** phương pháp chấm điểm là tài sản độc quyền của nhà cung cấp
hệ thống — hãng xe. Hãng khởi tạo bộ luật từ dữ liệu lớn do nhiều người có tư duy bán
hàng chấm tay. Khi tư vấn viên dùng hằng ngày, agent gom các ý mới lặp lại trong chat
thành "ứng viên xu hướng"; người phía hãng duyệt và phát hành bộ luật phiên bản mới.
Càng nhiều người dùng, bộ luật càng sát thị trường (data flywheel).

**Bối cảnh:** thị trường ô tô Việt Nam (sản phẩm giá trị cao); hãng **chỉ bán xe
điện**. Mỗi đại lý có sẵn
bảng khách hàng: PII, thông tin liên lạc, ghi chú tổng quan của người đã và đang
phụ trách. Tư vấn viên liên lạc với khách ở nền tảng khác (điện thoại, Zalo,
Messenger) và ngại nhập liệu CRM thủ công.

_Chưa có số liệu đo nỗi đau (thời gian, tỉ lệ lead nóng bị bỏ lỡ)._

## 2. Persona chính

**Người dùng — tư vấn viên bán hàng tại đại lý ô tô.** Quản lý danh sách lead gồm cả
khách cũ (đã mua) và khách mới. Cần nhìn tổng quan để tự xếp ưu tiên liên hệ. MVP có
một tư vấn viên.

**Khách hàng trả tiền — hãng xe.** Cung cấp hệ thống cho mạng lưới đại lý, sở hữu và
phát hành bộ luật chấm điểm. Trong MVP, PO đóng vai hãng (ADR-007).
