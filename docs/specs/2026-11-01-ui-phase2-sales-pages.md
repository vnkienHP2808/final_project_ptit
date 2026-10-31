# Đợt 2: chuyển nhóm Bán hàng sang design system — Sản phẩm, Hóa đơn, Khách hàng

**Ngày:** 01/11/2026 · **Nhánh:** `feature/ui-ux` · **Nền:** commit `aa51c96` (Đợt 1)
**Spec gốc:** `docs/specs/2026-11-01-ui-design-system-foundation.md` (bảng chia đợt ở §1, quy tắc chung ở §2 và §8)

## 1. Mục tiêu
- Ba trang `/products`, `/invoices`, `/customers` cùng mọi modal con **không còn import `antd` hay `@ant-design/icons`**. Giao diện chỉ dùng `@/shared/design-system`.
- **Giữ nguyên nghiệp vụ.** Các hook (`hooks/use-*.ts(x)`), service, kiểu dữ liệu, quyền (`menu.constant.ts`) và câu chữ thông báo không đổi.
  - Ngoại lệ duy nhất: `modal.confirm` của Ant Design trong các hook `use-*-actions` chuyển sang `useConfirm()`.
- **Giữ nguyên luồng.** Màn hình nào đang là modal thì vẫn là hộp thoại. Không tách thành trang chi tiết riêng, không thêm route.
  - Trang chi tiết sản phẩm trong UI kit (`ProductDetailScreen`) chỉ dùng làm tham khảo bố cục cho hộp thoại chi tiết.
- **Mỗi trang xong là một commit:** `Hoàn thiện Trang Sản phẩm`, `Hoàn thiện Trang Hóa đơn`, `Hoàn thiện Trang Khách hàng`. Khoảng 2 tiếng push một lần, người dùng xem commit trước khi push.

## 2. Hiện trạng (đã khảo sát)
| Trang | File | Dòng | Thành phần Ant Design chính |
|---|---|---|---|
| Sản phẩm | 15 | 2.382 | Table + phân trang có chọn số dòng; Tabs; Descriptions (26 mục); Image có xem phóng to; Upload nhiều ảnh; InputNumber; Select; `modal.confirm`; modal rộng 920 và 1180 |
| Hóa đơn | 11 | 1.727 | Table; RangePicker; Select; Radio.Group; InputNumber; POS rộng 1120 (quét barcode, giỏ hàng, chọn khách, tổng tiền ở chân); modal QR chuyển khoản; `modal.confirm` |
| Khách hàng | 11 | 1.520 | Table; Select; Descriptions; modal lịch sử (960), chi tiết hóa đơn (1080), form (620), tra cứu POS (560); `modal.confirm` |

Ba trang có chung khung: tiêu đề (`*-header`), thanh lọc (`*-toolbar`), bảng (`*-table`) và các modal.

## 3. Thư viện cần bổ sung trước khi chuyển trang
Chỉ bổ sung những gì ba trang này thật sự cần, kèm test.

1. **`Dialog` thêm cỡ `xl`.**
   - Rộng 1120 px, thêm token `--layout-dialog-xl` trong lớp token bổ sung của app, không sửa file token gốc.
   - Thân hộp thoại tự cuộn khi cao quá màn hình.
   - Dùng cho POS, form sản phẩm, chi tiết sản phẩm, chi tiết hóa đơn, lịch sử khách hàng.
   - Modal cũ rộng 920–1180 px quy về `lg` (760) hoặc `xl` (1120), tùy lượng cột.
2. **`Pagination` thêm chọn số dòng mỗi trang:** prop `pageSizeOptions?: number[]` và `onPageSizeChange?(size)`, mặc định `[10, 20, 50]` như hiện tại. Bỏ trống hai prop thì giữ nguyên giao diện gốc.
3. **`ImagePreview`** (mới, thay `Image` có preview):
   - Ảnh nhỏ bấm được để mở lớp xem lớn. Nhiều ảnh thì dùng phím ← → để chuyển.
   - Đóng bằng Esc hoặc bấm nền; dùng chung ngăn xếp lớp `useLayer`.
   - Ảnh lỗi thì hiện `Thumb` với icon `picture`.
4. **`ImageUploadGrid`** (mới, thay `Upload listType="picture-card"` ở form sản phẩm):
   - Lưới ảnh đã có, mỗi ảnh có nút "Đặt làm ảnh chính" và "Xóa/Khôi phục" (giữ đúng logic `deletedImageIds`, `primaryImageId` hiện có).
   - Cuối lưới là ô thêm ảnh dùng `FileUpload` (`accept='image/*'`); ảnh mới chọn hiện xem trước bằng `URL.createObjectURL` và được thu hồi khi gỡ.
5. **Ba lỗi nhỏ còn lại từ review Đợt 1:**
   - **Reset ô nhập:** `NumberInput`, `DatePicker`, `DateRangePicker` xóa chữ gõ sai khi giá trị ngoài bị đặt lại, kể cả đặt lại về cùng giá trị `null`. Bộ lọc hóa đơn có nút "Xóa lọc" nên cần sửa ngay.
   - **Ô số có phần thập phân:** nếu `decimals > 0` mà người dùng gõ dấu chấm (`8.5`, `1.500`), không đoán nghĩa. Ô báo lỗi kèm gợi ý "Dùng dấu phẩy cho phần thập phân".
   - **`useThemeMode`:** giữ trạng thái trong bộ nhớ, không đọc localStorage mỗi lần render; vẫn hoạt động khi trình duyệt chặn bộ nhớ.

## 4. Quy tắc chuyển đổi (áp dụng cho cả ba trang)
| Ant Design | Design system |
|---|---|
| `Table` + `pagination` | `Card flush` gồm `FilterBar`, `DataTable` (cột `align: 'num'` cho tiền và số lượng; `empty` = `StateView`), `Pagination` ở chân thẻ |
| `Card` | `Card` |
| `Tabs` | `Tabs`, giữ tham số `?tab=` trên URL |
| `Descriptions` | `DescriptionList` (`layout='stacked'`, hai cột khi rộng) |
| `Alert` | `Alert` (nút "Thử lại" ở `actions`) |
| `Empty` | `StateView kind='empty' \| 'no-results'` |
| `Spin` khi tải | `DataTable loading` (skeleton) hoặc `StateView kind='loading'` |
| `Tag` màu | `Tag tone` / `StatusBadge` (trạng thái hóa đơn, phương thức thanh toán đã có trong `STATUS_MAP`) |
| `Input` / `Input.Search` | `Input` / `SearchInput` |
| `InputNumber` tiền / số lượng | `MoneyInput` / `NumberInput` |
| `Select` ít lựa chọn | `Select`; nhiều lựa chọn hoặc có tìm kiếm (khách hàng, nhóm hàng) → `Combobox` |
| `RangePicker` | `DateRangePicker` |
| `Radio.Group` (phương thức thanh toán) | `SegmentedControl` |
| `Modal` | `Dialog` (cỡ theo §3.1); chân hộp: "Hủy" rồi nút chính, riêng POS có tổng tiền bên trái |
| `modal.confirm` | `useConfirm()` (`tone='danger'` cho xóa và hủy hóa đơn) |
| `Tooltip` + `Button` icon | `IconButton` có `label` |
| `Avatar` vuông, ảnh sản phẩm | `Thumb` / `ImagePreview` |
| `Typography`, `Flex`, `Space` | Thẻ HTML + class Tailwind theo token (`text-text-muted`, `gap-*`…) |
| `shared/components/form-field` | `Field` (file dùng chung giữ lại cho các trang đợt 3–5 chưa chuyển) |

- Tiền hiển thị bằng `Money`, ngày bằng `DateText` (DD/MM/YYYY, giờ 24h). Mã hóa đơn, SKU, barcode dùng class `sb-mono`.
- Tiêu đề trang dùng `PageHeader`: tên, mô tả, nút. Nút chính đặt cuối.
- Nếu có helper format riêng trong `*.util.ts` (vd. `formatCurrency`) thì đổi sang `formatMoney` / `formatVnNumber` của design system khi kết quả giống nhau. Khác nhau thì giữ helper cũ.

## 5. Từng trang
### 5.1 Sản phẩm (`/products`)
- **Tab Sản phẩm:**
  - Thanh lọc: tìm theo tên; nhóm (`Combobox`); số kết quả; "Xóa lọc".
  - Bảng: ảnh `Thumb` 40 px; tên kèm mô tả và đơn vị; nhóm (`Tag`); VAT; số biến thể; tồn kho tô màu theo `getStockTone`; nút xem, sửa, xóa.
  - Phân trang có chọn số dòng.
- **Tab Nhóm hàng:** bảng nhóm, tìm kiếm, thêm/sửa/xóa; form nhóm cỡ `sm`.
- **Chi tiết sản phẩm** (`xl`):
  - Bố cục theo `ProductDetailScreen`: ảnh và thông tin chung (`DescriptionList`), bảng biến thể (SKU và barcode dạng `sb-mono`, giá dạng `Money`, tồn kho), ảnh xem lớn bằng `ImagePreview`.
  - Không thêm nút trợ lý AI (đợt 6).
- **Form sản phẩm** (`xl`): thông tin chung; bảng biến thể sửa trực tiếp trong bảng (Input, `MoneyInput`, `NumberInput`, thêm/xóa dòng); ảnh (`ImageUploadGrid`). Giữ nguyên toàn bộ kiểm tra hiện có: barcode bắt buộc với biến thể mới, không trùng barcode, giữ `originalBarcode`.
- **Tra cứu POS** (`sm`): ô quét barcode, kết quả bằng `DescriptionList` và `Money`.

### 5.2 Hóa đơn (`/invoices`)
- **Thanh lọc:** khoảng ngày (`DateRangePicker`), khách hàng (`Combobox` với `onSearch` gọi `use-customer-options`), phương thức thanh toán (`Select`), "Xóa lọc" (cần sửa lỗi reset ở §3.5).
- **Bảng:** số hóa đơn (`sb-mono`); thời gian (`DateText mode='datetime'`); khách hàng; phương thức (`StatusBadge kind='payment'`); tổng tiền (`Money strong`); trạng thái (`StatusBadge kind='invoice'`); thao tác.
- **POS** (`xl`):
  - Trái: ô quét barcode, tự focus khi mở và sau mỗi lần thêm; giỏ hàng `DataTable compact` với số lượng `NumberInput` và nút bỏ dòng.
  - Phải: khách hàng (`Combobox` hoặc khách lẻ), phương thức (`SegmentedControl`: Tiền mặt / Chuyển khoản), `TransactionSummary` (tạm tính, VAT, tổng).
  - Chân: tổng thanh toán bên trái; "Đóng" và nút chính ("Thu tiền mặt" hoặc "Tạo QR chuyển khoản") bên phải.
  - Logic tính tiền, quét và gửi giữ nguyên.
- **QR chuyển khoản** (`md`): ảnh QR, nội dung, nút sao chép; thông báo theo polling hiện có; xác nhận và hủy dùng `useConfirm`.
- **Chi tiết hóa đơn** (`xl`): `DescriptionList` và bảng dòng hàng, kèm hàng tổng (`DataTable summary`).

### 5.3 Khách hàng (`/customers`)
- **Thanh lọc:** tìm kiếm, nhóm khách (`Select`: Bán lẻ / Bán sỉ / VIP).
- **Bảng:** mã, tên, điện thoại, nhóm (`Tag`), thao tác.
- **Form** (`md`): giữ nguyên các luật kiểm tra hiện có.
- **Lịch sử mua** (`xl`) và **chi tiết hóa đơn của khách** (`xl`): `DataTable` kèm `Pagination`.
- **Tra cứu POS** (`sm`).

## 6. Kiểm thử
- **Test component** (Vitest + Testing Library) cho từng trang, mock service hoặc hook giống cách đã làm ở Đợt 1:
  - bảng hiển thị dữ liệu; khi không có quyền ghi thì ẩn nút thêm/sửa/xóa; phân trang và đổi số dòng gọi đúng handler;
  - xóa → `useConfirm` → hook xóa được gọi; bấm "Hủy" thì không gọi;
  - form sản phẩm: báo lỗi barcode thiếu hoặc trùng; payload gửi đi giữ `originalBarcode`; ảnh xóa/khôi phục/ảnh chính đúng `deletedImageIds` và `primaryImageId`;
  - POS: quét barcode thêm dòng, quét lại thì cộng số lượng; tổng tiền đúng; đổi phương thức đổi nhãn nút; giỏ trống thì khóa nút; không gửi hai lần;
  - bộ lọc hóa đơn: "Xóa lọc" xóa cả chữ gõ sai trong ô ngày.
- **Test thư viện mới:** `ImagePreview` (mở/đóng, Esc chỉ đóng lớp trên cùng, ← →), `ImageUploadGrid`, `Pagination` chọn số dòng, `Dialog xl`, cùng ba lỗi nhỏ ở §3.5.
- **Kiểm tra không còn Ant Design:** một test quét `src/app/pages/{products,invoices,customers}/**`, không được có `from 'antd'` hay `@ant-design/icons`.
- **Đối chiếu ảnh:**
  - Playwright với dữ liệu giả cho các API của ba trang (fixture JSON trong scratchpad), chụp ở 1440 px: danh sách, chi tiết, form, POS, QR, lịch sử khách.
  - Ghi `docs/verification/ui-phase2-20261101/NOTES.md`.
- Mỗi commit trang phải qua `npx vitest run`, `npx tsc -b`, `npm run lint`, `npm run build`.

## 7. Ngoài phạm vi
- Đổi luồng (trang chi tiết riêng, route mới), thêm cột hoặc bộ lọc mới (vd. lọc "Tồn kho" trong UI kit), tính năng mới.
- Nút trợ lý AI trong trang (đợt 6).
- Giao diện tối (vẫn tắt đến khi chuyển xong các trang).
- Các trang của đợt 3–5 và `shared/components/form-field`, `check-box` (còn trang khác dùng).

## 8. Rủi ro
| Rủi ro | Cách giảm |
|---|---|
| Form sản phẩm (764 dòng) và POS (543 dòng) dễ lệch logic khi viết lại | Chỉ thay phần hiển thị. Logic trạng thái và handler giữ nguyên dòng; test hành vi được viết trước khi sửa |
| Không có backend platform để chạy thật | Test component có mock, cộng ảnh chụp với API giả; ghi rõ trong NOTES những gì chưa kiểm được trên backend thật |
| Hộp thoại 1120 px trên màn nhỏ hơn 1280 px | Ngoài phạm vi responsive (spec gốc §8); `Dialog` giới hạn `max-width: calc(100vw - 48px)` |
