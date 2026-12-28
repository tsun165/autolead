// Chat is still mocked until the agent lands; leads and catalog come from the API (src/api.js).
export const mockInitialMessages = [
  { id: '1', role: 'agent', type: 'write', text: 'Đã cập nhật anh Minh (#12)\nTài chính: chưa rõ → đủ nếu vay\nĐiểm: 58 warm → 79 hot' },
  { id: '2', role: 'agent', type: 'ask', text: 'Có 2 khách tên Minh:', options: ['Minh #12 · VF8', 'Minh #40 · VF3'] },
  { id: '3', role: 'agent', type: 'confirm', text: 'Cần xác nhận đổi trạng thái từ cũ → mới (đã mua)' },
  { id: '4', role: 'agent', type: 'reject', text: 'Tính năng xem trọng số điểm không nằm trong phạm vi hỗ trợ của tôi.' },
  { id: '5', role: 'user', type: 'text', text: 'VF 5 còn màu gì?' },
  { id: '6', role: 'agent', type: 'stock', text: 'Tồn kho VF 5 Plus:\n- Đỏ: 468tr · còn 5\n- Cam: 468tr · còn 3\n- Xanh: 468tr · hết hàng' },
  { id: '7', role: 'user', type: 'text', text: 'Cảm ơn.' },
  { id: '8', role: 'agent', type: 'text', text: 'Không có gì! Hãy cho tôi biết nếu bạn cần hỗ trợ thêm.' }
];
