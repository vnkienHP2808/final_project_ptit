# Các mục còn lại trong Excel — 04/11/2026

Cập nhật sau đó: đã chạy Playwright với **backend/PostgreSQL/Redis/MinIO thật**, bao gồm lưu gỡ và khôi phục liên kết nhân viên. Phát hiện và sửa thêm cột thao tác trang Nhân viên ở 1280px. Xem [kết quả kiểm tra thật](../playwright-real-backend-20261104/NOTES.md). Các giới hạn về backend thật bên dưới ghi trạng thái của lượt fixture trước đó.

Nguồn phạm vi: `C:\Users\Admin\Downloads\Nhận xét giao diện.xlsx`, các mục ngoài scrollbar/tooltip đã xử lý ở đợt trước. Không sửa workbook.

## Thay đổi

| Mục phản ánh | Kết quả |
| --- | --- |
| Dashboard và Hóa đơn: select khó đọc khi tối | Option/optgroup của Select dùng màu nền và chữ theo theme, áp dụng cả chọn số dòng. Kiểm tra CSS thực tế của option trên bộ lọc hóa đơn và phân trang; Dashboard dùng cùng component. |
| Hóa đơn: tỷ lệ cột | Tăng phần khách hàng/thanh toán, giảm phần kho/mã; cân đối thao tác. Badge/tag khi xuống dòng được tăng chiều cao, không đè chữ. |
| Hóa đơn: lựa chọn thanh toán lệch kích thước | Hai nút Tiền mặt/Chuyển khoản QR chia đều chiều rộng vùng điều khiển. |
| Sản phẩm: mũi tên chưa rõ nghĩa | Thêm nút “Xem chi tiết”, bỏ cột mũi tên; bấm dòng và bàn phím vẫn mở chi tiết. |
| Sản phẩm: ảnh nào cũng có +3 | Bỏ số ảnh còn lại trên từng thumbnail trong gallery. Ảnh tóm tắt vẫn có số ảnh còn lại. Bấm từng ảnh vẫn mở đúng ảnh và chuyển đủ bộ ảnh. |
| Phiếu nhập hàng: cột thao tác chưa hợp lý | Ưu tiên chiều rộng nhà cung cấp, thu gọn cột thao tác. Phiếu nháp có bốn nút xếp 2×2; phiếu hoàn tất chỉ có nút chi tiết. |
| Kiểm kê: trạng thái trong mã phiếu | Tạo cột Trạng thái riêng ngay sau Mã phiếu. |
| Đối soát ngân hàng: tỷ lệ cột | Tăng phần nội dung chuyển khoản/mã giao dịch, cân phần thao tác. |
| Quy tắc lương: khoảng cách cột | Tăng phần tên/mô tả, thu gọn nhóm/hiệu lực/trạng thái. |
| Chấm công: ngày tương lai nhập được nhưng không hiện sau lưu | Chọn phương án chặn nhập ngày tương lai. Lịch không mở editor của ngày tương lai; bảng khóa cả công và OT. Handler đổi ô cũng chặn ngày tương lai. Ngày hiện tại/quá khứ vẫn nhập được. |
| Nghỉ phép: nút Chi tiết trùng mũi tên | Giữ nút Chi tiết và bấm dòng, bỏ mũi tên; tăng phần nhân viên/lý do. |
| Tài khoản: Họ tên và SĐT | Hai trường cùng hàng từ breakpoint sm, màn hình nhỏ vẫn xếp dọc. |
| Tài khoản: bỏ chọn hồ sơ nhân viên | Thêm nút Bỏ chọn; hỗ trợ cả tạo/sửa. Bỏ chọn khi sửa gửi yêu cầu gỡ liên kết rõ ràng tới backend. |

## Lưu bỏ liên kết hồ sơ

Backend trước đây hiểu `employeeId: null` là giữ nguyên liên kết. Bổ sung `unlinkEmployee: true` cho `UpdateUserRequest`; khi đó backend gỡ `employee.user` và lưu hồ sơ, vẫn kiểm tra quyền quản lý tài khoản như trước. Null/bỏ trống cờ vẫn giữ nguyên hành vi cũ. Không chấp nhận đồng thời cờ gỡ và employeeId khác null. Đã cập nhật API spec và kiểu frontend.

Cần dùng cùng phiên bản frontend/backend mới để thao tác bỏ liên kết được lưu. Không thay đổi vai trò hoặc thu hồi phiên chỉ vì bỏ liên kết. Không có migration cơ sở dữ liệu.

## Xác minh

- **149 kiểm thử frontend phân biệt đạt** trên 9 file liên quan. Lượt đầu có hai assertion cũ của trang Tài khoản còn tìm tooltip ẩn bên trong dòng; đã sửa thành hover và kiểm tra tooltip đang hiển thị qua portal. Chạy lại cả 22 test của file Tài khoản đạt. Các test mới xác minh bỏ liên kết và ngày tương lai, test sản phẩm xác minh nút chi tiết mới. Xem [tóm tắt kiểm thử](test-results.json).
- **12 test backend AdminUserAuthorizationTest đạt**, gồm gỡ liên kết rõ ràng, bỏ trống cờ giữ liên kết, từ chối vừa gắn vừa gỡ và các kiểm tra quyền hiện có.
- **Production build, ESLint và diff check đạt**. Cảnh báo bundle >500kB có từ trước.
- **66 cấu hình bố cục và 116 kiểm tra thao tác đạt** bằng Playwright/Chromium: 1280/1440/1920px, sáng/tối, sidebar mở, dữ liệu API fixture lấy từ các test trong repo, ngày cố định 15/11/2026.
- Đo document/main và khung bảng fit không dư ngang quá 1px; nút thao tác không tràn khỏi ô. Bảng công nhiều ngày vẫn có cuộn thật bên trong bảng.
- Kiểm tra option có nền không trong suốt và chữ khớp màu select; hai lựa chọn thanh toán bằng chiều rộng; trạng thái kiểm kê đúng cột; không còn mũi tên trùng.
- Kiểm tra gallery với bốn ảnh: chỉ ảnh tóm tắt có +3, gallery không có số đếm lặp; bấm ảnh thứ ba mở đúng ảnh, chuyển tiếp sang ảnh thứ tư.
- Kiểm tra form tài khoản: Họ tên/SĐT thẳng hàng, bỏ chọn gửi đúng payload, lưu và mở lại vẫn bỏ liên kết trong API fixture. Không gửi thay đổi tới hệ thống thật.
- Chấm công: ngày 16/11 khóa, ngày 15/11 vẫn mở; bảng khóa công và OT ngày 16, ngày quá khứ vẫn nhập.
- Không ghi nhận JavaScript error hoặc API ngoài fixture dự kiến. Số đo đầy đủ: [browser-results.json](browser-results.json).

Ảnh dialog được chụp lại với animation tắt để không ghi hình giữa hiệu ứng mở. Đã xem trực tiếp ảnh Hóa đơn, Phiếu nhập, Kiểm kê, Gallery và form Tài khoản.

## Ảnh

- [Hóa đơn sáng](light-invoices.png), [tối](dark-invoices.png).
- [Hai lựa chọn thanh toán](light-payment.png).
- [Phiếu nhập hàng](light-purchase-orders.png), [Kiểm kê](light-stocktakes.png), [Nghỉ phép](light-leave-requests.png).
- [Gallery sản phẩm](light-gallery.png).
- [Form tài khoản tối](dark-account-form.png).
- [Lịch chấm công](light-attendance.png).

## Giới hạn

Lượt này kiểm tra giao diện với API fixture và backend unit test; chưa chạy lại toàn bộ luồng lưu liên kết trên backend thật hoặc popup select native của Edge. Không thanh toán, gửi mail hay thay đổi quyền trên dữ liệu thật. Các sửa scrollbar và tooltip đã push ở commit trước; các thay đổi đợt này hiện chưa commit/push.
