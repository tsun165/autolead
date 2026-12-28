# AutoLead — frontend

Giao diện tư vấn viên: landing, đăng nhập, tour lần đầu, màn Lead, màn Danh mục, sidebar chat (modal nạp Excel,
panel "Luồng AI"). React + Vite + Tailwind.

- Căn cứ thiết kế: [`docs/diagrams/ui-wireframe.md`](../docs/diagrams/ui-wireframe.md)
  (thắng skill `design-taste-frontend` khi mâu thuẫn; skill đó chỉ dùng cho landing).
- Dữ liệu: màn Lead, Danh mục và sidebar chat gọi API thật qua `src/api.js` (đổi hình dạng
  response sang dạng giao diện dùng). Tải trang = mở phiên chat mới. Dev: Vite proxy `/api` →
  `http://localhost:8000`.
- Bản build (`dist/`) được FastAPI phục vụ ở `/` (`src/main.py`).

```bash
npm install
npm run dev      # http://localhost:5173
npm run build    # ra dist/
```
