# Kiểm tra scrollbar và tooltip bằng trình duyệt — 04/11/2026

Cập nhật sau kiểm tra: lỗi bảng lương trống bên dưới **đã sửa ở local**. Đã kiểm tra lại 48 trạng thái bố cục và 12 tooltip; xem [bản sửa và bằng chứng sau sửa](../payroll-empty-fix-20261104/NOTES.md). Nội dung còn lại lưu kết quả trước khi sửa trường hợp này.

## Kết luận

- **Tooltip đạt trong phạm vi đã kiểm tra:** 46 lượt kiểm tra hover/focus, tất cả nằm trong viewport, không bị header hoặc vùng cuộn che. Có ảnh của nút theme sát mép trên, Cache dài trên Dashboard, thao tác hàng đầu Phiếu nhập hàng, lịch sử hóa đơn và Bảng lương.
- **Scrollbar của bảng thường đạt:** 143 trạng thái trang với backend thật không có tràn ngang ở `main` hoặc khung bảng `layout='fit'`. Không có bubble tooltip ẩn còn nằm trong DOM ở trạng thái nghỉ.
- **Còn một lỗi xác nhận được:** Bảng lương của tháng chưa có dữ liệu vẫn cuộn ngang ở 1280/1440px, dù chưa có dòng lương. Đã gặp với backend thật và tái hiện bằng API fixture. Chưa sửa trường hợp này trong lượt kiểm tra.
- Bảng lương có dữ liệu vẫn có nhiều cột cần cuộn ngang. Vùng tổng thu nhập, tổng khấu trừ và thực nhận nằm ngoài vùng cuộn, nhìn thấy được trước/sau khi cuộn.

## Môi trường và phạm vi

- Bản nguồn: `785b6ee` cộng các thay đổi local của `Tooltip`, `IconButton`, CSS tooltip và `DataTable`; chưa commit/push các thay đổi local.
- Trình duyệt: Chromium headless qua Playwright, locale `vi-VN`, timezone `Asia/Ho_Chi_Minh`.
- Kích thước viewport: 1280×900, 1440×900, 1920×900. Không phải kiểm tra trên Edge đang mở của người dùng; Computer Use không kết nối ổn định nên đã chuyển sang Playwright theo yêu cầu người dùng.
- Backend thật: frontend `localhost:5173`, Spring Boot `127.0.0.1:8088`, PostgreSQL/Redis riêng cho kiểm thử, đăng nhập bằng tài khoản seed. Không thực hiện tạo/chốt/hủy/xóa dữ liệu hay thay đổi quyền.
- 13 trang: Dashboard, Hóa đơn bán hàng, Khách hàng, Sản phẩm, Phiếu nhập hàng, Kiểm kê kho, Nhà cung cấp, Đối soát ngân hàng, Mức thuế VAT, Quy tắc lương, Bảng lương, Nhân viên, Tài khoản.

### Lượt quét với backend thật

Đã lưu **143 trường hợp = 13 trang × 11 cấu hình**. Gồm cả sáng/tối, sidebar mở/thu gọn và ba chiều rộng trên. Cấu hình **1920px, tối, sidebar thu gọn** chưa hoàn tất vì lượt chạy bị ngắt; không tính thành 156 trường hợp đạt.

Với mỗi trang, đo `scrollWidth/clientWidth` của document, body, main và các khung bảng sau khi tải dữ liệu, font và skeleton. Sai số cho phép 1px. Kiểm tra tooltip bằng bounding rectangle, vị trí fixed/portal ngoài khung bảng và hit testing tại điểm giữa/gần góc bubble. Để hit test bubble `pointer-events: none`, chỉ tạm bật pointer events trong phép đo rồi khôi phục ngay.

Kết quả lưu trong [results.json](results.json):

- 0 trường hợp main tràn ngang.
- 0 bảng `layout='fit'` tràn ngang.
- 0 tooltip bubble ở trạng thái nghỉ.
- 24 lượt tooltip đạt.
- Không ghi nhận JavaScript error hoặc API HTTP >=400 trong các lượt đã lưu.

### Kiểm tra bổ sung bằng API fixture

Sau khi môi trường bị ngắt, Docker không khởi động lại được trong thời gian kiểm tra. Phần bổ sung dùng **API fixture trong browser context riêng**, không thay đổi frontend hoặc backend. Thông tin phiên là fixture không có quyền truy cập backend; mọi API trong context này được Playwright trả dữ liệu mẫu. Không coi kết quả này là kiểm thử tích hợp backend.

Đã kiểm tra 24 trạng thái bố cục: bảng lương có dữ liệu, bảng lương trống, lịch sử hóa đơn 10 dòng và form sửa khách hàng, mỗi trạng thái tại ba kích thước và hai theme. Có 22 lượt tooltip, gồm hover, focus bàn phím, cột thao tác sticky sau khi cuộn ngang và nút sửa disabled. Không có main/dialog/bảng fit tràn ngang; cả 22 tooltip đạt. Không có JavaScript error hoặc API request ngoài fixture dự kiến. Số đo: [fixture-results.json](fixture-results.json).

## Lỗi còn lại: bảng lương trống

Sidebar mở, theme sáng hoặc tối:

| Viewport | Khung bảng `clientWidth` | `scrollWidth` | Dư ngang |
| --- | ---: | ---: | ---: |
| 1280px | 967px | 1399px | 432px |
| 1440px | 1127px | 1399px | 272px |
| 1920px | 1607px | 1607px | 0px |

Backend thật cũng ghi nhận ở sidebar thu gọn: dư 256px tại 1280px và 96px tại 1440px.

Nguyên nhân riêng: `DataTable` vẫn dựng đầy đủ header của bảng lương ở layout auto khi không có dữ liệu; bề rộng tối thiểu theo nội dung header lớn hơn khung. Không do tooltip: không có bubble khi nghỉ và vùng cuộn main vẫn vừa khung. Hướng xử lý tiếp là để trạng thái trống vừa khung, chỉ dùng bảng rộng khi có dòng dữ liệu. Chưa triển khai trong lần test này.

Ảnh: [bảng lương trống, 1440px, API fixture](fixture-payroll-empty.png).

## Ảnh đã xem trực tiếp

- [Hóa đơn, backend thật](page-invoices.png): bảng đủ cột, không có phần dư ngang.
- [Tooltip Phiếu nhập hàng, backend thật](table-purchase-orders.png): hiện trên header Thao tác, không bị che/cắt.
- [Tooltip theme, backend thật](theme-header.png): tự chuyển xuống dưới nút sát mép trên.
- [Tooltip Cache, backend thật](dashboard-cache.png): xuống dòng trong giới hạn 320px, không đẩy Dashboard rộng ra.
- [Lịch sử hóa đơn, API fixture](fixture-customer-history-light-1440.png): bảng nằm trong dialog, tooltip thoát khỏi vùng cắt.
- [Bảng lương sáng, API fixture](fixture-payroll-light-1440.png) và [tối](fixture-payroll-dark-1440.png): tooltip hàng đầu nổi trên header, tổng lương dễ thấy.

## Giới hạn

Chưa kiểm tra đầy đủ mọi form/modal trong Excel, mọi mức zoom, thiết bị di động hoặc browser engine khác. Không dùng lượt này để kết luận về upload ảnh, màu select tối, tỷ lệ cột, ảnh +3 hay nghiệp vụ chấm công. Các kiểm thử unit/build/lint của lần sửa trước không chạy lại vì lượt này chỉ thêm bằng chứng kiểm tra, không sửa implementation.
