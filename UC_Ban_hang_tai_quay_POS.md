# Use case: Bán hàng tại quầy (POS)

**Kịch bản chi tiết — SmallBiz Manager**

## 1. Mở màn hình bán hàng

| Bước | Mô tả |
|---|---|
| 1.1 | Nhân viên (NV) nhấn **Bán hàng tại quầy** trên thanh điều hướng |
| 1.2 | Hệ thống hiển thị màn hình POS gồm: ô quét/nhập mã sản phẩm (tự focus), ô tìm theo tên, ô chọn khách hàng (mặc định "Khách lẻ"), danh sách đơn đang bán, khu vực tính tiền |
| 1.3 | Hệ thống load danh sách kho → NV chọn kho xuất (mặc định kho chính) |
| 1.4 | Khởi tạo đơn đang bán rỗng (`items = []`, `customerId = null`). Đơn này chỉ nằm ở frontend, server chưa lưu gì cho tới khi thanh toán |

## 2. Thêm sản phẩm vào đơn

| Bước | Mô tả |
|---|---|
| 2.1 | NV quét mã vạch hoặc gõ tay mã vạch/SKU rồi nhấn Enter (máy quét hoạt động như bàn phím, gõ nhanh và tự gửi Enter) |
| 2.2 | Hệ thống tra biến thể theo khớp chính xác: barcode trước, không thấy thì SKU. Chỉ lấy biến thể và sản phẩm chưa bị xóa. Trả về: `variantId`, `sku`, `barcode`, `productName`, `variantName`, `attributes`, `unit`, `salePrice`, `taxRate`, `availableStock` (tồn của kho đang chọn), `maxDiscountRate` (trần của sản phẩm/nhóm sản phẩm) |
| 2.3 | Nếu NV tìm theo tên: hệ thống trả danh sách gợi ý (tối đa 10 dòng, mỗi dòng là một biến thể) → NV chọn đúng biến thể. Quét mã vạch thì không cần bước chọn này vì mỗi mã vạch ứng với đúng một biến thể |
| 2.4 | Thêm dòng vào đơn với số lượng 1. Quét lại cùng biến thể thì tăng số lượng của dòng đó, không tạo dòng mới |
| 2.5 | Cảnh báo ngay khi số lượng vượt `availableStock` và không cho thêm (chỉ để hỗ trợ thao tác, việc kiểm tra thật ở bước 6) |
| 2.6 | Frontend tính bản nháp các số tiền (công thức ở mục 4) và cập nhật tổng |
| 2.7 | Lặp bước 2.1–2.6 cho các sản phẩm tiếp theo |

## 3. Chọn khách hàng (tùy chọn, làm bất kỳ lúc nào)

| Bước | Mô tả |
|---|---|
| 3.1 | NV tìm khách: quét mã thẻ / nhập SĐT / mã / tên |
| 3.2 | Hệ thống trả về: `customerId`, `name`, `phone`, `customerGroup`, `point`, `defaultDiscountRate`, `maxDiscountRate` (lấy từ cấu hình nhóm khách) |
| 3.3 | NV chọn khách → gán `customerId` cho đơn |
| 3.4 | Hệ thống áp chiết khấu mặc định theo nhóm cho các dòng mà NV chưa tự nhập chiết khấu |
| 3.5 | Giao diện hiển thị: "Khách: [Tên] — Nhóm: [WHOLESALE] — CK mặc định: 10%" |
| 3.6 | Không chọn khách thì đơn được tính như khách nhóm RETAIL, không có `customerId` và không tích điểm |

## 4. Xem và sửa đơn đang bán

| Hành động | Mô tả |
|---|---|
| Sửa số lượng | Cảnh báo nếu vượt tồn → tính lại dòng và tổng |
| Nhập chiết khấu dòng | NV nhập % (chỉ một kiểu %, không nhập số tiền). Hệ thống chặn nếu vượt trần của dòng (xem Quy tắc chiết khấu). Để trống thì dùng chiết khấu mặc định của nhóm |
| Xóa dòng | Tính lại tổng |
| Xem chi tiết dòng | SKU, tên, số lượng, đơn giá, CK%, tiền CK, thuế, thành tiền |

### Công thức tính (mỗi dòng, làm tròn đến đồng, HALF_UP)

```
lineSubtotal = quantity × unitPrice
lineDiscount = round(lineSubtotal × discountRate / 100)
lineTaxable  = lineSubtotal − lineDiscount
lineTax      = round(lineTaxable × taxRate / 100)
lineTotal    = lineTaxable + lineTax
```

**Tổng hóa đơn:**

```
subtotal        = Σ lineSubtotal
discount_amount = Σ lineDiscount
tax_amount      = Σ lineTax
total_amount    = Σ lineTotal   (tức là subtotal − discount_amount + tax_amount)
```

### Quy tắc chiết khấu

- `discountRate` áp dụng cho dòng = `discountRate` NV nhập; nếu để trống thì = `min(defaultDiscountRate của nhóm, trần dòng)`.
- Trần dòng = giá trị nhỏ nhất trong các mức không null: `roles.max_discount_rate` của NV (nhiều vai trò thì lấy mức cao nhất), `products.max_discount_rate`, `categories.max_discount_rate`, `customer_group_policies.max_discount_rate`, và **50%** (trần cứng của hệ thống).
- NV nhập vượt trần thì từ chối, không tự cắt xuống.

## 5. Thanh toán

| Bước | Mô tả |
|---|---|
| 5.1 | Hệ thống hiển thị: Tổng tiền hàng, Tổng chiết khấu, Tổng thuế, Tổng thanh toán |
| 5.2 | NV chọn một phương thức: Tiền mặt (CASH) hoặc Chuyển khoản (TRANSFER) |
| 5.3 | Nếu CASH: NV nhập tiền khách đưa → giao diện hiển thị tiền thối (khách đưa − tổng thanh toán). Tiền khách đưa phải ≥ tổng thanh toán |
| 5.4 | Nếu TRANSFER: NV xác nhận đã nhận tiền |
| 5.5 | NV nhấn **Hoàn tất** → gửi yêu cầu checkout |

## 6. Hoàn tất hóa đơn (1 transaction)

| Bước | Mô tả |
|---|---|
| 6.1 | Đọc lại từ DB giá bán, thuế, chiết khấu mặc định và các trần chiết khấu. Mọi con số tiền do server tính, không dùng số client gửi |
| 6.2 | Kiểm tra: kho tồn tại; khách (nếu có) chưa bị xóa; từng biến thể và sản phẩm chưa bị xóa; chiết khấu từng dòng ≤ trần; số lượng > 0 |
| 6.3 | Khóa theo `(variantId, warehouseId)` (theo thứ tự `variantId` tăng dần để tránh deadlock), tính tồn từ `stock_movements`, kiểm tra `quantity ≤ tồn` cho từng dòng |
| 6.4 | Sinh mã `HD_YYYYMMDD_XXX` bằng `CodeGenerator` với `seqKey` theo ngày, số thứ tự ít nhất 3 chữ số |
| 6.5 | Tạo `invoices`: `type = SALE`, `status = COMPLETED`, `payment_status = PAID`, `paid_amount = total_amount`, `payment_method`, `warehouse_id`, `customer_id` (null nếu khách lẻ), `created_by` |
| 6.6 | Tạo `invoice_items` cho từng dòng, lưu snapshot `unit_price`, `discount_rate`, `discount_amount`, `tax_category_id`, `tax_amount`, `line_total` |
| 6.7 | Tạo `stock_movements`: `type = OUT`, `reference_type = INVOICE`, `reference_id = invoiceId`, mỗi dòng một bản ghi |
| 6.8 | Nếu có khách: `point += floor(total_amount / 10.000)` (hệ số cấu hình được) |
| 6.9 | Trả về `InvoiceDetailResponse` đầy đủ để in |
| 6.10 | Có lỗi ở bất kỳ bước nào thì rollback toàn bộ |

## 7. In và kết thúc

| Bước | Mô tả |
|---|---|
| 7.1 | In hóa đơn (nhiệt 58/80mm hoặc A5) từ `InvoiceDetailResponse` |
| 7.2 | Thông báo: "Bán hàng thành công — Mã HD: HD_20261010_001" |
| 7.3 | Reset đơn đang bán: giữ kho đang chọn, xóa khách và các dòng |

## Ngoại lệ

| Tình huống | Xử lý |
|---|---|
| Mã vạch/SKU không tồn tại hoặc sản phẩm đã ngừng kinh doanh | Báo "Không tìm thấy sản phẩm với mã X" (404) |
| Số lượng vượt tồn | Báo kèm tồn hiện có, không tạo hóa đơn |
| Chiết khấu vượt trần | Báo mức trần cho phép của dòng đó |
| Khách đã bị xóa | Báo chọn khách khác hoặc bán cho khách lẻ |
| Tiền khách đưa nhỏ hơn tổng thanh toán (CASH) | Báo thiếu bao nhiêu |
| Giá hoặc thuế đã đổi giữa lúc quét và lúc thanh toán | Hệ thống dùng giá hiện tại, response trả đúng số cuối cùng để NV thấy trước khi in |
| Hai NV bán cùng sản phẩm cùng lúc làm hết tồn | Người xử lý sau nhận lỗi vượt tồn ở bước 6.3 |

## Dữ liệu cấu hình cần có trước

| Nơi lưu | Cột liên quan |
|---|---|
| `customer_group_policies` | `customer_group`, `default_discount_rate`, `max_discount_rate` (cột `default_discount_amount` hiện chưa dùng trong POS) |
| `categories`, `products` | `max_discount_rate` |
| `roles` | `max_discount_rate` |
| `warehouses` | `id`, `name`, `is_default` |
| Hằng số hệ thống | trần chiết khấu 50%, hệ số tích điểm |

## API

```
GET  /api/pos/init                                        # { warehouses[], defaultWarehouseId }
GET  /api/pos/variants/lookup?code=&warehouseId=          # quét/nhập mã: khớp chính xác, trả 1 kết quả
GET  /api/pos/variants/search?keyword=&warehouseId=       # gõ tên: tối đa 10 gợi ý
GET  /api/pos/customers/search?keyword=                   # tìm khách (kèm CK mặc định và trần)
POST /api/pos/checkout                                    # body: CheckoutRequest → InvoiceDetailResponse
GET  /api/invoices/{id}/print                              # dữ liệu in
```

### CheckoutRequest

```
customerId (nullable)
warehouseId
items[] → { variantId, quantity, discountRate (nullable = dùng mặc định) }
paymentMethod (CASH / TRANSFER)
cashReceived (nullable, chỉ khi CASH, dùng để tính tiền thối, không lưu)
```

Request không có `unitPrice`, `taxRate`, các trường chiết khấu của nhóm, `type`, `note` hay `referenceNo`: những thứ server tự quyết định hoặc `invoices` chưa có cột lưu.

### InvoiceDetailResponse

```
id, code, createdAt, cashier, warehouse, customer (name, phone, point sau khi cộng)
items[] → variantId, sku, productName, variantName, quantity, unitPrice,
          discountRate, discountAmount, taxRate, taxAmount, lineTotal
subtotal, discountAmount, taxAmount, totalAmount
paymentMethod, paidAmount, cashReceived, changeAmount (tính khi trả về, không lưu)
earnedPoint
```

## Các kiểm tra bắt buộc ở service

- Từng dòng: `quantity > 0`, và `quantity ≤ tồn(variant, warehouse)` (có khóa, trong transaction).
- `discountRate ≤ trần dòng`.
- CASH thì `cashReceived ≥ totalAmount`.
- Kho tồn tại; khách (nếu có) chưa bị xóa; biến thể và sản phẩm chưa bị xóa.
- Toàn bộ số tiền trong `invoices`/`invoice_items` do server tính lại.
