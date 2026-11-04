# Nguyên nhân scrollbar còn xuất hiện sau đợt sửa UI

Ngày rà: 03/11/2026. Bản gốc đối chiếu: commit `785b6ee` trên `feature/ui-ux`.

Cập nhật 04/11/2026: đã kiểm tra bằng Playwright; xem [kết quả và ảnh](../scrollbar-tooltip-20261104/NOTES.md). Tooltip đạt các lượt đã kiểm tra, bảng thường không còn tràn ngang; còn trường hợp bảng lương trống. Những ghi chú "chưa đo bằng trình duyệt" bên dưới phản ánh trạng thái tại lần rà 03/11.

Nguồn: workbook nhận xét tester cung cấp ngày 03/11/2026, 15 sheet và 20 ảnh đính kèm. Có 13 sheet đề cập scrollbar: Dashboard, Hóa đơn bán hàng, Khách hàng, Sản phẩm, Phiếu nhập hàng, Kiểm kê kho, Nhà cung cấp, Đối soát ngân hàng, Mức thuế VAT, QUy tắc lương, Bảng lương, Nhân viên, Tài khoản. Không sửa workbook.

## Những gì ảnh và source cho thấy

- `Dashboard!D5` và ảnh đi kèm: vùng nội dung phải cuộn ngang, tiêu đề bị khuất khi vùng nội dung đã cuộn. Dashboard có tooltip dài ở nhãn Cache và số liệu so sánh.
- `'Hóa đơn bán hàng'!D17`, `'Khách hàng'!D5` và ảnh lịch sử hóa đơn: thanh ngang xuất hiện dù bảng hiển thị đủ các cột trên khung desktop rộng.
- `'Phiếu nhập hàng'!D5`: tooltip của các nút thao tác bị tiêu đề cột che. Ảnh `'Bảng lương'!D5` cũng thể hiện tooltip nằm dưới cột Thao tác.
- `'Hóa đơn bán hàng'!D29`: tooltip của nút bóng đèn trên header bị cắt ở mép trên.

## Nguyên nhân chung đã bỏ sót

Hai component `Tooltip` và `IconButton` trước đây cùng tự dựng bubble ngay bên trong phần tử tham chiếu, thường là ô cuối bảng. CSS bubble dùng `position: absolute`, `left: 50%`, `white-space: nowrap` và `opacity: 0` khi chưa hover.

Bubble tuyệt đối không tham gia luồng bố cục thông thường, nhưng phần hình học tràn ra ngoài của nó vẫn có thể được tính vào scrollable overflow. `opacity: 0` chỉ làm trong suốt; không loại bỏ phần tử và vùng hình học của nó. Vì vậy:

1. Khung `.sb-table-wrap { overflow: auto }` có thể có `scrollWidth > clientWidth` do bubble, trong khi bản thân bảng vẫn vừa khung.
2. Tooltip dài ở bên phải dashboard cũng có thể làm vùng cuộn chính rộng thêm.
3. Bubble vẫn nằm trong vùng cuộn và stacking context của ô thao tác, nên bị cắt hoặc bị header sticky đè, kể cả khi đã đặt z-index lớn cho bubble.
4. Đặt tooltip lên trên nút header mà không xử lý biên viewport khiến nội dung giải thích có thể nằm ngoài mép trên.

Đây là nguyên nhân chung phù hợp với mẫu lỗi trong các ảnh. Chưa đo geometry trực tiếp trên trình duyệt trong lần rà này, nên không khẳng định đây là nguyên nhân duy nhất của mọi trang/form.

## Vì sao đợt sửa trước chưa xử lý được

- Đợt trước tập trung vào độ rộng cột, tỷ lệ cột và container; chưa xử lý tooltip đang tạo phần tràn bên ngoài bảng.
- `IconButton` lặp lại markup tooltip thay vì dùng component `Tooltip`, nên sửa một nơi cũng chưa đủ.
- Chế độ `fit` còn tự đặt `minWidth = số cột × 96px`, có thể ép một bảng tràn trong khung hẹp dù caller không yêu cầu chiều rộng tối thiểu.
- Bộ test dùng `jsdom` và `css: false`. Các kiểm thử dữ liệu, thao tác và build không đo layout, `scrollWidth/clientWidth`, clipping hay stacking thực tế. Việc chốt lỗi hiển thị chỉ từ các kiểm thử đó là thiếu.

## Thay đổi đã thực hiện, chưa commit/push

- `Tooltip.tsx`: chỉ mount bubble khi hover hoặc focus; render bubble qua FloatingPortal ngoài vùng cuộn, dùng positioning fixed và autoUpdate.
- Tooltip dùng flip/shift để điều chỉnh khi sát mép viewport; nội dung có giới hạn chiều rộng và được xuống dòng.
- `IconButton.tsx`: dùng chung `Tooltip`, bỏ bản tooltip riêng.
- `core.css`: bỏ cơ chế ẩn bằng opacity và positioning tương đối với nút; giữ style hiển thị, màu sắc, z-index của bubble.
- `DataTable.tsx`: chỉ áp dụng minWidth khi caller truyền rõ ràng, bỏ công thức cố định theo số cột.
- Giữ scrolling thật của bảng nhiều cột như chấm công/bảng lương và vùng cuộn dọc của form dài.

## Xác minh

- 135 kiểm thử thuộc 14 file liên quan: đạt.
- 4 kiểm thử mới của Tooltip kiểm tra: không mount lúc ẩn; bubble đang mở nằm ngoài vùng cuộn bảng; mở bằng focus và đóng bằng Escape; hỗ trợ trigger không phải nút và nút disabled.
- Production build: đạt. Có cảnh báo kích thước chunk >500 kB đã tồn tại sau khi đồng bộ remote; không phải lỗi build.
- ESLint: đạt, không có lỗi/cảnh báo.
- `git diff --check`: đạt.
- Browser inventory vẫn báo `The browser access host is unavailable`. Chưa đo scrollbar trước/sau trên ứng dụng thật. Không dùng unit test/build làm bằng chứng thay cho bước này.

## Kiểm tra trực quan cần thực hiện trước khi chốt

Đo `scrollWidth` và `clientWidth` của main, khung bảng và thân dialog tại 1280/1440/1920px, cả sáng/tối, sidebar mở/thu gọn. Kiểm tra ở trạng thái chưa hover, hover và focus vào nút cuối bên phải, mở tooltip dài của Cache trên Dashboard và nút theme trên header. Khung dữ liệu đủ rộng cần không có thanh ngang; bảng thực sự nhiều cột vẫn phải truy cập được toàn bộ dữ liệu.

Các nhận xét còn lại về select tối, tỷ lệ cột, ảnh +3, nhãn hành động, chấm công tương lai và form tài khoản là các mục riêng trong workbook, chưa được đánh dấu hoàn tất bởi bản sửa nguyên nhân scrollbar này.
