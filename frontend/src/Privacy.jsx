// /privacy (ADR-039, wireframe mục 8): written for a real deployment; the last line says this build runs on
// mock data. Every mechanism named here is what the system really does.

import React from 'react';

export default function Privacy() {
  return (
    <div className="flex-1 overflow-auto p-8 bg-surface/30">
      <div className="max-w-3xl mx-auto bg-background border border-border rounded-xl p-8 shadow-sm prose dark:prose-invert prose-sm">
        <h1>Quyền riêng tư và bảo vệ dữ liệu khách hàng</h1>
        <p>
          AutoLead xử lý dữ liệu cá nhân của khách theo pháp luật Việt Nam về bảo vệ dữ liệu cá nhân (Luật Bảo vệ dữ liệu
          cá nhân 2025 và các văn bản hướng dẫn).
        </p>
        <ul>
          <li>
            <b>Bên chịu trách nhiệm:</b> đại lý triển khai AutoLead là bên kiểm soát dữ liệu khách. AutoLead xử lý dữ liệu
            theo chỉ dẫn của đại lý.
          </li>
          <li>
            <b>Dữ liệu và mục đích:</b> tên gọi, kênh liên lạc, ghi chú của tư vấn viên về nhu cầu và các mốc mua xe (lái
            thử, đặt cọc), chỉ dùng để chăm sóc khách và xếp thứ tự ưu tiên. Không lưu tuổi, thu nhập, bản mệnh, khoảng
            cách từ nhà tới showroom. Không bán hay chia sẻ dữ liệu ngoài các nhà cung cấp nêu dưới đây.
          </li>
          <li>
            <b>Sự đồng ý:</b> tư vấn viên chỉ ghi thông tin khách đã đồng ý cung cấp cho đại lý; khách rút đồng ý thì
            ngừng xử lý.
          </li>
          <li>
            <b>AI xử lý thế nào:</b> số điện thoại, email, CCCD, biển số, Zalo, Messenger được <b>che trước khi gửi tới
            AI</b>. Mô hình <code>gpt-oss-120b</code> (trợ lý chat) và <code>DeepSeek-V4-Flash</code> (nạp bảng tính) qua
            FPT AI Factory. AI chỉ đề xuất: điểm tính theo barem, mọi lệnh ghi do hệ thống kiểm bằng code, việc quan
            trọng cần tư vấn viên bấm xác nhận.
          </li>
          <li>
            <b>Lưu ở đâu, bao lâu:</b> cơ sở dữ liệu Postgres (Supabase), máy chủ ứng dụng ở Singapore, dữ liệu theo dõi
            AI ở Langfuse (chỉ văn bản đã che); một số máy chủ đặt ngoài Việt Nam. Ghi chú gốc và lịch sử thay đổi được
            giữ để truy lại; nhật ký trợ lý AI giữ 90 ngày, dữ liệu theo dõi AI giữ 30 ngày.
          </li>
          <li>
            <b>Quyền của khách:</b> được biết, xem, sửa, yêu cầu ngừng xử lý hoặc xoá dữ liệu bằng cách gửi yêu cầu tới
            đại lý. Trên ứng dụng, "xoá" là ẩn khỏi danh sách; xoá hẳn do đại lý thực hiện theo yêu cầu.
          </li>
          <li>
            <b>Khi có sự cố:</b> tắt tính năng liên quan, đánh giá phạm vi, thông báo cho khách bị ảnh hưởng và cơ quan
            chức năng theo thời hạn luật định. Thấy trợ lý sai, bấm "Báo sai" trên câu trả lời.
          </li>
        </ul>
        <p className="border-t border-border pt-4 text-xs">
          Bản hiện tại là bản demo của đội Softmax (P-102, AI20K Cohort 4), chạy trên dữ liệu khách giả (mock). Đội phát
          triển không chịu trách nhiệm về việc lộ, lọt hay sử dụng sai dữ liệu cá nhân thật được nhập vào bản demo, hoặc
          phát sinh khi sản phẩm được triển khai, vận hành sau này.
        </p>
      </div>
    </div>
  );
}
