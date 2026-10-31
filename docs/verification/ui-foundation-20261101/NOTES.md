# Đối chiếu giao diện Đợt 1: nền tảng design system (01/11/2026)

## Cách chụp
- Chạy dev server Vite ở cổng 3000. Không có backend platform: mọi request `/api/**` bị chặn và trả 503, nên các trang hiện trạng thái lỗi "Backend tắt khi chụp".
- Vào khung app bằng phiên giả trong localStorage (không có token thật): người dùng "Trần Thu Hà", role OWNER và ACCOUNTANT.
- Chụp bằng Playwright, khung nhìn 1440×900, ở cả theme sáng và tối. Script nằm trong scratchpad, không đưa vào repo.
- Không có lỗi JavaScript nào trên trang (`pageerror` = 0) ở cả hai theme.

| Ảnh | Nội dung |
|---|---|
| 01-login-* | Trang Đăng nhập |
| 02-login-validation-* | Bấm Đăng nhập khi để trống, hiện lỗi dưới từng ô |
| 03-home-* | Khung app: Sidebar nhóm theo design system, TopBar, trang chủ cũ (Ant Design) |
| 04-products-* | Trang Sản phẩm cũ (Ant Design) nằm trong khung mới |
| 05-account-menu-* | Menu tài khoản: Đổi mật khẩu, Giao diện tối/sáng, Đăng xuất |
| 06-change-password-* | Hộp thoại Đổi mật khẩu mới |
| 07-sidebar-collapsed-* | Sidebar thu gọn còn 72 px |

## Khớp với design system (`ui_kits/web-app`)
- **Trang Đăng nhập** khớp `LoginScreen`: ảnh nền phủ tối, thẻ rộng 380 px bo 16, logo ghép. Ở theme tối thì dùng biểu tượng kèm chữ "SmallBiz Manager", nút chính màu xanh `#2456E0`.
- **Sidebar** khớp `shell.jsx`: nền slate-900, chia các nhóm Bán hàng, Kho & mua hàng, Tài chính & thuế, Nhân sự, Hệ thống. Mục đang mở được tô sáng và có vạch xanh bên trái. Thu gọn còn icon.
  - "Bảng lương" nằm trong nhóm Tài chính & thuế, vì `shell.jsx` không có mục này.
- **TopBar**: breadcrumb ở bên trái; ở bên phải là avatar viết tắt, họ tên và các vai trò ghép bằng dấu phẩy.
- Toast, hộp thoại, ô nhập và nút đều dùng token design system. Hộp thoại đổi được màu theo theme tối.
- **Trang Ant Design cũ** (Trang chủ, Sản phẩm) nhận màu chính, font Be Vietnam Pro và bo góc 6 px qua theme tạm. Ở theme sáng, các trang này đứng chung khung mới không lệch tông.

## Điểm lệch (cần người dùng quyết)
1. **Theme tối trên các trang cũ.** Một số trang Ant Design gắn cứng nền trắng bằng class Tailwind, ví dụ thẻ bộ lọc ở trang Sản phẩm (ảnh 04-products-dark).
   - Ở theme tối, thẻ đó vẫn trắng và nhãn chữ sáng gần như không đọc được.
   - Sẽ tự hết khi từng trang được chuyển sang design system (đợt 2–5).
   - Trước mắt có hai cách: (a) ẩn mục "Giao diện tối" cho tới khi chuyển xong các trang; (b) giữ nguyên và chấp nhận các trang cũ lệch ở theme tối.
2. Menu tài khoản mở thẳng dưới nút và che một phần nút "Tra cứu POS" của trang. Đây là hành vi bình thường của menu nổi, không phải lỗi.
3. Ở chế độ thu gọn, tên mục hiện bằng tooltip mặc định của trình duyệt (thuộc tính `title`), giống bản gốc design system, không phải tooltip có style riêng.

## Cập nhật sau review cuối (cùng ngày)
- Ảnh đã chụp lại sau các bản sửa. Thứ tự cascade layer giờ là: `theme, base, antd, components, utilities`.
  - Ant Design vào layer riêng `antd` qua `StyleProvider layer`.
  - Token và reset phần tử của design system ở layer `base`; CSS component ở layer `components`.
- Kiểm tra trên trình duyệt:
  - chữ mục Sidebar có màu `#cbd5e1` (không bị màu link của Ant Design đè);
  - nút chính của Ant Design: nền `#2456E0`, chữ trắng.
- Tác dụng phụ trên trang cũ: class Tailwind giờ thắng CSS Ant Design. Một vài chỗ trên trang cũ thay đổi nhẹ theo class đã viết sẵn trong code, ví dụ nhãn bộ lọc ở trang Sản phẩm nhỏ hơn.
- Mở hộp Đổi mật khẩu thì focus vào ô "Mật khẩu hiện tại" (ảnh 06).
- **Quyết định về giao diện tối (người dùng chọn phương án a):** tạm tắt giao diện tối cho toàn app.
  - Cờ `DARK_MODE_ENABLED = false` trong `src/shared/hook/useThemeMode.ts`.
  - Menu tài khoản không còn mục "Giao diện tối". Lựa chọn tối đã lưu trước đó bị bỏ qua (không xóa).
  - Bật lại khi các trang đã chuyển sang design system. Các ảnh `*-dark.png` ở đây ghi lại tình trạng trước khi tắt.
