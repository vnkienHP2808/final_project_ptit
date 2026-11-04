# Sửa scrollbar bảng lương trống — 04/11/2026

## Thay đổi

`frontend/src/app/pages/payrolls/components/payroll-table/index.tsx` hiển thị `StateView` trực tiếp khi chưa có dòng lương. Lúc tải lần đầu dùng trạng thái loading; tải xong vẫn trống thì hiển thị hướng dẫn “Tính lương”. Không dựng 15 header bảng rộng cho hai trạng thái này.

Khi có dữ liệu, vẫn dùng bảng nhiều cột có cuộn ngang và cột thao tác sticky. Ba tổng quan thu nhập, khấu trừ, thực nhận nằm ngoài vùng cuộn. Không sửa nghiệp vụ tính/duyệt/chi lương hoặc các bảng khác.

## Kiểm tra

- 18 kiểm thử có sẵn của trang bảng lương: đạt, gồm chọn kỳ, tính lương, duyệt, chi, sửa dòng, phân trang và chi tiết.
- Production build: đạt; cảnh báo chunk >500kB có từ trước.
- ESLint: đạt.
- Playwright/Chromium với API fixture trong context riêng: **48/48 trạng thái bố cục đạt**. Gồm 3 chiều rộng 1280/1440/1920px × 2 theme × 2 trạng thái sidebar × 4 trạng thái dữ liệu: tải ban đầu, trống, có dữ liệu, có dữ liệu chuyển về trống qua nút tải lại.
- Document, main và card không có phần dư ngang quá 1px. Trạng thái tải ban đầu/trống không còn khung bảng cuộn; trạng thái có dữ liệu vẫn có bảng và tổng lương bên ngoài vùng cuộn.
- **12/12 tooltip** trên bảng có dữ liệu nằm trong viewport và nằm ngoài khung bảng.
- Không có JavaScript error hoặc request ngoài API fixture dự kiến. Đây là kiểm tra layout và chuyển trạng thái UI, không phải kiểm tra tích hợp backend thật sau sửa.
- Xem [số đo đầy đủ](results.json).

Trước sửa, bảng trống dư 432px ở 1280px và 272px ở 1440px khi sidebar mở. Sau sửa, card và main dư **0px** tại cả hai chiều rộng, cả sáng/tối và cả hai trạng thái sidebar.

## Ảnh sau sửa đã xem

- [Bảng trống, sáng, 1440px](empty-light-1440.png).
- [Bảng có dữ liệu và tooltip, tối, 1440px](populated-dark-1440.png).

Có thêm ảnh [bảng trống tối](empty-dark-1440.png), [bảng có dữ liệu sáng](populated-light-1440.png). Đối chiếu [ảnh trước sửa](../scrollbar-tooltip-20261104/fixture-payroll-empty.png).

Thay đổi hiện ở local, chưa commit/push.
