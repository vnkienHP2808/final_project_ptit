-- =====================================================================
-- Seed dữ liệu dev/test cho SmallBiz Manager
-- Chạy sau db/init.sql:
--   psql -U <user> -d <db> -f db/init.sql
--   psql -U <user> -d <db> -f db/seed.sql
-- Không chạy trên production. Có thể chạy lại nhờ ON CONFLICT / NOT EXISTS.
-- =====================================================================

-- Seed default policies
INSERT INTO customer_group_policies (customer_group, default_discount_rate, max_discount_rate)
VALUES
    ('RETAIL', 0, 10),
    ('WHOLESALE', 10, 30),
    ('VIP', 15, 50)
ON CONFLICT (customer_group) DO NOTHING;

-- =====================================================================
-- DỮ LIỆU MẪU PHỤC VỤ DEV/TEST (không phải dữ liệu nghiệp vụ thật)
-- Mật khẩu cả 2 tài khoản là "123456" (đã băm BCrypt) — ĐỔI NGAY ở môi
-- trường production. Chạy lại script cũng an toàn nhờ ON CONFLICT.
-- =====================================================================

-- Vai trò mẫu tối thiểu (tài liệu chưa chốt danh mục roles)
INSERT INTO roles (name, code, description)
VALUES
    (N'Quản trị viên', 'ADMIN', N'Toàn quyền hệ thống'),
    (N'Chủ doanh nghiệp', 'OWNER', N'Chủ sở hữu, toàn quyền cao nhất'),
    (N'Nhân viên kho', 'WAREHOUSE_STAFF', N'Quản lý nhập/xuất/kiểm kê kho'),
    (N'Nhân viên bán hàng', 'SALES_STAFF', N'Bán hàng tại quầy'),
    (N'Kế toán', 'ACCOUNTANT', N'Quản lý công nợ, thu chi'),
    (N'Nhân sự', 'HR_STAFF', N'Quản lý tài khoản và hồ sơ nhân viên')
ON CONFLICT (code) DO NOTHING;

-- 2 tài khoản mẫu: created_by NULL vì là tài khoản khởi tạo đầu tiên
INSERT INTO users (full_name, username, password, email, phone, status)
VALUES
    (N'Vũ Nhân Kiên', 'nhankien', '$2a$10$hfUgYjAOjNv3pZBoUie6qeWLgYz7TctrS1FTgmk3pFaar6Jfs9AyW', 'kien@smallbiz.local', NULL, 'ACTIVE'),
    (N'Admin', 'admin', '$2a$10$hfUgYjAOjNv3pZBoUie6qeWLgYz7TctrS1FTgmk3pFaar6Jfs9AyW', 'admin@smallbiz.local', NULL, 'ACTIVE')
ON CONFLICT (username) DO NOTHING;

-- Gán quyền ADMIN cho tài khoản admin, OWNER cho Vũ Nhân Kiên
INSERT INTO user_roles (user_id, role_id)
SELECT u.id, r.id
FROM users u CROSS JOIN roles r
WHERE (u.username = 'admin' AND r.code = 'ADMIN')
   OR (u.username = 'nhankien' AND r.code = 'OWNER')
ON CONFLICT DO NOTHING;

-- Tài khoản nghiệp vụ mẫu để test màn hình quản lý tài khoản.
-- Mật khẩu chung: 123456 (đã băm BCrypt).
INSERT INTO users (full_name, username, password, email, phone, status)
VALUES
    (N'Nguyễn Thị Hồng', 'hr01',
        '$2a$10$hfUgYjAOjNv3pZBoUie6qeWLgYz7TctrS1FTgmk3pFaar6Jfs9AyW',
        'hr01@smallbiz.local', '0912345678', 'ACTIVE'),
    (N'Trần Văn Kế', 'ketoan01',
        '$2a$10$hfUgYjAOjNv3pZBoUie6qeWLgYz7TctrS1FTgmk3pFaar6Jfs9AyW',
        'ketoan01@smallbiz.local', '0912345679', 'ACTIVE'),
    (N'Lê Thị Mai', 'banhang01',
        '$2a$10$hfUgYjAOjNv3pZBoUie6qeWLgYz7TctrS1FTgmk3pFaar6Jfs9AyW',
        'banhang01@smallbiz.local', '0912345680', 'LOCKED'),
    (N'Phạm Văn Kho', 'khovu01',
        '$2a$10$hfUgYjAOjNv3pZBoUie6qeWLgYz7TctrS1FTgmk3pFaar6Jfs9AyW',
        'khovu01@smallbiz.local', '0912345681', 'INACTIVE')
ON CONFLICT (username) DO NOTHING;

INSERT INTO user_roles (user_id, role_id)
SELECT u.id, r.id
FROM users u CROSS JOIN roles r
WHERE (u.username = 'hr01' AND r.code = 'HR_STAFF')
   OR (u.username = 'ketoan01' AND r.code = 'ACCOUNTANT')
   OR (u.username = 'banhang01' AND r.code = 'SALES_STAFF')
   OR (u.username = 'khovu01' AND r.code = 'WAREHOUSE_STAFF')
ON CONFLICT DO NOTHING;

-- Hồ sơ công ty mặc định (id = 1): ADMIN sửa lại tên/mã số thuế + TK nhận QR ở màn hình cài đặt
INSERT INTO company_info (id, name, tax_code, bank_bin, bank_account_no, bank_account_name)
    OVERRIDING SYSTEM VALUE
VALUES (1, 'SmallBiz', '0000000000', NULL, NULL, NULL)
ON CONFLICT (id) DO NOTHING;

-- =====================================================================
-- SEED PHỤC VỤ TEST API KHÁCH HÀNG (dev only)
-- Khách: 1 lẻ chưa mua gì (xóa được), 1 sỉ đang nợ, 1 sỉ đã trả hết.
-- =====================================================================

-- Thuế GTGT theo Luật Thuế GTGT 48/2024/QH15 (hiệu lực 01/7/2025):
-- 0% (xuất khẩu), 5% (thiết yếu), 10% (phổ thông).
-- Mức 8% là chính sách giảm 2% cho hàng hóa, dịch vụ đang chịu 10% theo
-- Nghị quyết 204/2025/QH15 và Nghị định 174/2025/NĐ-CP, áp dụng từ 01/7/2025
-- đến hết 31/12/2026 (trừ các nhóm không được giảm).
INSERT INTO tax_categories (name, rate, effective_from, effective_to, description)
VALUES
    ('VAT 0%', 0, '2025-07-01', NULL,
        'Hàng hóa, dịch vụ xuất khẩu; vận tải quốc tế; hàng hóa, dịch vụ không chịu thuế GTGT khi xuất khẩu theo Luật Thuế GTGT 48/2024/QH15.'),
    ('VAT 5%', 5, '2025-07-01', NULL,
        'Hàng hóa, dịch vụ thiết yếu: nước sạch, sách, thuốc chữa bệnh, thiết bị y tế, giáo dục, y tế... theo Luật Thuế GTGT 48/2024/QH15.'),
    ('VAT 8%', 8, '2025-07-01', '2026-12-31',
        'Mức giảm 2% cho hàng hóa, dịch vụ đang áp dụng 10% (trừ nhóm không được giảm) theo Nghị quyết 204/2025/QH15 và Nghị định 174/2025/NĐ-CP; áp dụng đến hết 31/12/2026.'),
    ('VAT 10%', 10, '2025-07-01', NULL,
        'Mức thuế suất phổ thông cho hàng hóa, dịch vụ không thuộc nhóm 0%, 5% hoặc không được giảm 8% theo Luật Thuế GTGT 48/2024/QH15.')
ON CONFLICT (name, effective_from) DO UPDATE
SET rate = EXCLUDED.rate,
    effective_to = EXCLUDED.effective_to,
    description = EXCLUDED.description;

-- Dọn các phiên bản VAT do seed cũ tạo, chỉ xóa khi chưa được dùng.
DELETE FROM tax_categories tc
WHERE tc.name IN ('VAT 0%', 'VAT 5%', 'VAT 8%')
  AND tc.effective_from IN ('2026-01-01', '2026-07-01')
  AND NOT EXISTS (SELECT 1 FROM products p WHERE p.tax_category_id = tc.id)
  AND NOT EXISTS (SELECT 1 FROM invoice_items ii WHERE ii.tax_category_id = tc.id)
  AND NOT EXISTS (SELECT 1 FROM purchase_order_items poi WHERE poi.tax_category_id = tc.id);

-- Chuyển sản phẩm đang dùng VAT 10% phiên bản cũ sang phiên bản hiện hành.
UPDATE products p
SET tax_category_id = (
    SELECT id FROM tax_categories WHERE name = 'VAT 10%' AND effective_from = '2025-07-01'
)
WHERE p.tax_category_id IN (
    SELECT id FROM tax_categories WHERE name = 'VAT 10%' AND effective_from = '2024-01-01'
);

-- Đóng phiên bản VAT 10% cũ nếu còn được chứng từ lịch sử tham chiếu.
UPDATE tax_categories
SET effective_to = '2025-06-30',
    description = 'Mức 10% trước khi Luật Thuế GTGT 48/2024/QH15 có hiệu lực'
WHERE name = 'VAT 10%' AND effective_from = '2024-01-01' AND effective_to IS NULL;

INSERT INTO categories (name)
VALUES ('Do uong')
ON CONFLICT (name) DO NOTHING;

INSERT INTO warehouses (name, address, is_default)
VALUES ('Kho trung tam', 'Quan 7, TP.HCM', true)
ON CONFLICT (name) DO NOTHING;

INSERT INTO products (name, category_id, unit, tax_category_id)
SELECT 'Nuoc suoi', (SELECT id FROM categories WHERE name = 'Do uong'), 'chai',
    (SELECT id FROM tax_categories WHERE name = 'VAT 10%' ORDER BY effective_from DESC LIMIT 1)
WHERE NOT EXISTS (SELECT 1 FROM products WHERE name = 'Nuoc suoi');

INSERT INTO product_variants (product_id, sku, barcode, variant_name, cost_price, sale_price, minimum_stock)
VALUES (
    (SELECT id FROM products WHERE name = 'Nuoc suoi' LIMIT 1),
    'TEST-WATER-500', '8930000000011', 'Chai 500ml', 6000, 100000, 10)
ON CONFLICT (sku) DO UPDATE SET barcode = COALESCE(product_variants.barcode, EXCLUDED.barcode);

-- KH-00001: khách lẻ, chưa mua gì -> test xóa thành công
-- KH-00002: khách sỉ, đã mua hàng (trả đủ, không công nợ)
-- KH-00003: khách sỉ, đã mua hàng -> test xóa mềm dù có lịch sử
INSERT INTO customers (code, name, phone, email, customer_group_policy_id)
VALUES
    ('KH-00001', 'Nguyen Van An', '0900000001', 'an@smallbiz.local', (SELECT id FROM customer_group_policies WHERE customer_group = 'RETAIL')),
    ('KH-00002', 'Tran Thi Bich', '0900000002', 'bich@smallbiz.local', (SELECT id FROM customer_group_policies WHERE customer_group = 'WHOLESALE')),
    ('KH-00003', 'Le Van Cuong', '0900000003', 'cuong@smallbiz.local', (SELECT id FROM customer_group_policies WHERE customer_group = 'WHOLESALE'))
ON CONFLICT (code) DO NOTHING;

-- HD-TEST-01: KH-00002 (trả đủ, không công nợ)
INSERT INTO invoices (code, customer_id, warehouse_id, subtotal, tax_amount, total_amount, payment_method, status, created_by)
VALUES ('HD-TEST-01',
    (SELECT id FROM customers WHERE code = 'KH-00002'),
    (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
    10000000, 1000000, 11000000, 'CASH', 'COMPLETED',
    (SELECT id FROM users WHERE username = 'admin'))
ON CONFLICT (code) DO UPDATE SET payment_method = EXCLUDED.payment_method;

INSERT INTO invoice_items (invoice_id, variant_id, quantity, unit_price, tax_category_id, tax_rate, tax_amount, line_total)
SELECT
    (SELECT id FROM invoices WHERE code = 'HD-TEST-01'),
    (SELECT id FROM product_variants WHERE sku = 'TEST-WATER-500'),
    100, 100000,
    (SELECT id FROM tax_categories WHERE name = 'VAT 10%' ORDER BY effective_from DESC LIMIT 1),
    10, 1000000, 11000000
WHERE NOT EXISTS (SELECT 1 FROM invoices WHERE code = 'HD-TEST-01' AND id IN (SELECT invoice_id FROM invoice_items));

-- HD-TEST-02: KH-00002 (trả đủ, không công nợ)
INSERT INTO invoices (code, customer_id, warehouse_id, subtotal, tax_amount, total_amount, payment_method, status, created_by)
VALUES ('HD-TEST-02',
    (SELECT id FROM customers WHERE code = 'KH-00002'),
    (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
    5000000, 500000, 5500000, 'TRANSFER', 'COMPLETED',
    (SELECT id FROM users WHERE username = 'admin'))
ON CONFLICT (code) DO UPDATE SET payment_method = EXCLUDED.payment_method;

INSERT INTO invoice_items (invoice_id, variant_id, quantity, unit_price, tax_category_id, tax_rate, tax_amount, line_total)
SELECT
    (SELECT id FROM invoices WHERE code = 'HD-TEST-02'),
    (SELECT id FROM product_variants WHERE sku = 'TEST-WATER-500'),
    50, 100000,
    (SELECT id FROM tax_categories WHERE name = 'VAT 10%' ORDER BY effective_from DESC LIMIT 1),
    10, 500000, 5500000
WHERE NOT EXISTS (SELECT 1 FROM invoices WHERE code = 'HD-TEST-02' AND id IN (SELECT invoice_id FROM invoice_items));

-- HD-TEST-03: KH-00003 (trả đủ, xóa mềm vẫn được)
INSERT INTO invoices (code, customer_id, warehouse_id, subtotal, tax_amount, total_amount, payment_method, status, created_by)
VALUES ('HD-TEST-03',
    (SELECT id FROM customers WHERE code = 'KH-00003'),
    (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
    2000000, 200000, 2200000, 'CASH', 'COMPLETED',
    (SELECT id FROM users WHERE username = 'admin'))
ON CONFLICT (code) DO UPDATE SET payment_method = EXCLUDED.payment_method;

INSERT INTO invoice_items (invoice_id, variant_id, quantity, unit_price, tax_category_id, tax_rate, tax_amount, line_total)
SELECT
    (SELECT id FROM invoices WHERE code = 'HD-TEST-03'),
    (SELECT id FROM product_variants WHERE sku = 'TEST-WATER-500'),
    20, 100000,
    (SELECT id FROM tax_categories WHERE name = 'VAT 10%' ORDER BY effective_from DESC LIMIT 1),
    10, 200000, 2200000
WHERE NOT EXISTS (SELECT 1 FROM invoices WHERE code = 'HD-TEST-03' AND id IN (SELECT invoice_id FROM invoice_items));

-- =====================================================================
-- SEED PHỤC VỤ TEST API NHÀ CUNG CẤP (dev only)
-- NCC-00001: dư đầu kỳ 5tr + 1 phiếu COMPLETED nợ 8tr (tổng nợ 13tr)
-- =====================================================================

INSERT INTO suppliers (code, name, tax_code, address, phone, email, contact_person, payment_term, opening_balance, status)
VALUES ('NCC-00001', 'Cong ty TNHH An Phat', '0312345678', 'KCN Tan Binh, TP.HCM',
    '0900000011', 'anphat@smallbiz.local', 'Anh Tuan', 'NET_30', 5000000, 'ACTIVE')
ON CONFLICT (code) DO NOTHING;

-- PN-TEST-01: tổng 11tr, đã trả 3tr (còn nợ 8tr)
INSERT INTO purchase_orders (code, supplier_id, warehouse_id, supplier_invoice_no, note, date, due_date,
    subtotal, tax_amount, total_amount, paid_amount, payment_status, status, created_by)
VALUES ('PN-TEST-01',
    (SELECT id FROM suppliers WHERE code = 'NCC-00001'),
    (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
    'HD-NCC-0001', 'Phieu nhap test', CURRENT_DATE, CURRENT_DATE + 30,
    10000000, 1000000, 11000000, 3000000, 'PARTIAL', 'COMPLETED',
    (SELECT id FROM users WHERE username = 'admin'))
ON CONFLICT (code) DO NOTHING;

INSERT INTO purchase_order_items (purchase_order_id, variant_id, quantity, unit_cost, tax_category_id, tax_rate, tax_amount, line_total)
SELECT
    (SELECT id FROM purchase_orders WHERE code = 'PN-TEST-01'),
    (SELECT id FROM product_variants WHERE sku = 'TEST-WATER-500'),
    100, 100000,
    (SELECT id FROM tax_categories WHERE name = 'VAT 10%' ORDER BY effective_from DESC LIMIT 1),
    10, 1000000, 11000000
WHERE NOT EXISTS (SELECT 1 FROM purchase_orders WHERE code = 'PN-TEST-01' AND id IN (SELECT purchase_order_id FROM purchase_order_items));

-- PC-TEST-01: phiếu chi 3tr phân bổ hết vào PN-TEST-01
INSERT INTO supplier_payments (code, supplier_id, amount, payment_method, payment_date, note, kind, created_by)
VALUES ('PC-TEST-01',
    (SELECT id FROM suppliers WHERE code = 'NCC-00001'),
    3000000, 'TRANSFER', CURRENT_DATE, 'Thanh toan dot 1', 'ORDER',
    (SELECT id FROM users WHERE username = 'admin'))
ON CONFLICT (code) DO NOTHING;

INSERT INTO supplier_payment_allocations (payment_id, purchase_order_id, amount)
SELECT
    (SELECT id FROM supplier_payments WHERE code = 'PC-TEST-01'),
    (SELECT id FROM purchase_orders WHERE code = 'PN-TEST-01'),
    3000000
WHERE NOT EXISTS (SELECT 1 FROM supplier_payment_allocations
    WHERE payment_id = (SELECT id FROM supplier_payments WHERE code = 'PC-TEST-01'));

-- =====================================================================
-- SEED BỔ SUNG: KHÁCH HÀNG / NHÀ CUNG CẤP / PHIẾU NHẬP (dev only)
-- Dùng cho demo 3 màn hình 04-customers, 05-suppliers, 06-purchase-orders.
-- Có nhiều mức VAT: 0% (xuất khẩu), 5% (sách), 8% (giảm 2025-2026), 10% (phổ thông).
-- Chạy lại an toàn nhờ ON CONFLICT / NOT EXISTS.
-- =====================================================================

-- Danh mục và sản phẩm hỗ trợ cho các dòng phiếu nhập/hóa đơn
INSERT INTO categories (name)
VALUES ('Do an vat'), ('Van phong pham'), ('Dich vu')
ON CONFLICT (name) DO NOTHING;

INSERT INTO products (name, category_id, unit, tax_category_id)
SELECT 'Tra xanh', (SELECT id FROM categories WHERE name = 'Do uong'), 'hop',
    (SELECT id FROM tax_categories WHERE name = 'VAT 8%' ORDER BY effective_from DESC LIMIT 1)
WHERE NOT EXISTS (SELECT 1 FROM products WHERE name = 'Tra xanh');

INSERT INTO products (name, category_id, unit, tax_category_id)
SELECT 'Ca phe rang xay', (SELECT id FROM categories WHERE name = 'Do uong'), 'goi',
    (SELECT id FROM tax_categories WHERE name = 'VAT 8%' ORDER BY effective_from DESC LIMIT 1)
WHERE NOT EXISTS (SELECT 1 FROM products WHERE name = 'Ca phe rang xay');

INSERT INTO products (name, category_id, unit, tax_category_id)
SELECT 'Banh quy bo', (SELECT id FROM categories WHERE name = 'Do an vat'), 'hop',
    (SELECT id FROM tax_categories WHERE name = 'VAT 8%' ORDER BY effective_from DESC LIMIT 1)
WHERE NOT EXISTS (SELECT 1 FROM products WHERE name = 'Banh quy bo');

INSERT INTO products (name, category_id, unit, tax_category_id)
SELECT 'Giay A4', (SELECT id FROM categories WHERE name = 'Van phong pham'), 'ram',
    (SELECT id FROM tax_categories WHERE name = 'VAT 8%' ORDER BY effective_from DESC LIMIT 1)
WHERE NOT EXISTS (SELECT 1 FROM products WHERE name = 'Giay A4');

INSERT INTO products (name, category_id, unit, tax_category_id)
SELECT 'Sach ke toan', (SELECT id FROM categories WHERE name = 'Van phong pham'), 'cuon',
    (SELECT id FROM tax_categories WHERE name = 'VAT 5%' ORDER BY effective_from DESC LIMIT 1)
WHERE NOT EXISTS (SELECT 1 FROM products WHERE name = 'Sach ke toan');

INSERT INTO products (name, category_id, unit, tax_category_id)
SELECT 'The dien thoai', (SELECT id FROM categories WHERE name = 'Dich vu'), 'the',
    (SELECT id FROM tax_categories WHERE name = 'VAT 10%' ORDER BY effective_from DESC LIMIT 1)
WHERE NOT EXISTS (SELECT 1 FROM products WHERE name = 'The dien thoai');

INSERT INTO products (name, category_id, unit, tax_category_id)
SELECT 'Ca phe nhan xuat khau', (SELECT id FROM categories WHERE name = 'Do uong'), 'bao',
    (SELECT id FROM tax_categories WHERE name = 'VAT 0%' ORDER BY effective_from DESC LIMIT 1)
WHERE NOT EXISTS (SELECT 1 FROM products WHERE name = 'Ca phe nhan xuat khau');

INSERT INTO product_variants (product_id, sku, barcode, variant_name, cost_price, sale_price, minimum_stock)
VALUES
    ((SELECT id FROM products WHERE name = 'Tra xanh' LIMIT 1),
        'TEST-TEA-001', '8930000000028', N'Hộp 20 túi', 25000, 45000, 20),
    ((SELECT id FROM products WHERE name = 'Ca phe rang xay' LIMIT 1),
        'TEST-COFFEE-001', '8930000000035', N'Gói 500g', 80000, 120000, 10),
    ((SELECT id FROM products WHERE name = 'Banh quy bo' LIMIT 1),
        'TEST-COOKIE-001', '8930000000042', N'Hộp 300g', 35000, 60000, 15),
    ((SELECT id FROM products WHERE name = 'Giay A4' LIMIT 1),
        'TEST-PAPER-A4', '8930000000059', N'Ram 500 tờ', 60000, 85000, 30),
    ((SELECT id FROM products WHERE name = 'Sach ke toan' LIMIT 1),
        'TEST-BOOK-001', '8930000000066', N'Sách A5 200 trang', 50000, 80000, 20),
    ((SELECT id FROM products WHERE name = 'The dien thoai' LIMIT 1),
        'TEST-PHONECARD-100', '8930000000073', N'Thẻ 100.000đ', 95000, 100000, 50),
    ((SELECT id FROM products WHERE name = 'Ca phe nhan xuat khau' LIMIT 1),
        'TEST-COFFEE-EXPORT', '8930000000080', N'Bao 60kg', 5000000, 6500000, 5)
ON CONFLICT (sku) DO UPDATE SET barcode = COALESCE(product_variants.barcode, EXCLUDED.barcode);

-- Khách hàng đa dạng nhóm, điểm tích lũy và lịch sử mua hàng
INSERT INTO customers (code, name, phone, email, address, customer_group_policy_id, point, note)
VALUES
    ('KH-00004', N'Phạm Minh Đức', '0900000004', 'duc@smallbiz.local',
        N'12 Nguyễn Trãi, Q.1, TP.HCM',
        (SELECT id FROM customer_group_policies WHERE customer_group = 'RETAIL'), 120, N'Khách quen mua lẻ'),
    ('KH-00005', N'Hoàng Thị Lan', '0900000005', 'lan@smallbiz.local',
        N'45 Lê Lợi, Q.3, TP.HCM',
        (SELECT id FROM customer_group_policies WHERE customer_group = 'VIP'), 850, N'Khách VIP, ưu tiên chiết khấu'),
    ('KH-00006', N'Đỗ Quang Huy', '0900000006', 'huy@smallbiz.local',
        N'78 Cách Mạng Tháng 8, Q.10, TP.HCM',
        (SELECT id FROM customer_group_policies WHERE customer_group = 'WHOLESALE'), 300, N'Mua sỉ định kỳ'),
    ('KH-00007', N'Võ Ngọc Mai', '0900000007', 'mai@smallbiz.local',
        N'23 Phan Xích Long, Phú Nhuận, TP.HCM',
        (SELECT id FROM customer_group_policies WHERE customer_group = 'RETAIL'), 45, NULL),
    ('KH-00008', N'Bùi Thanh Tùng', '0900000008', 'tung@smallbiz.local',
        N'56 Trường Chinh, Tân Bình, TP.HCM',
        (SELECT id FROM customer_group_policies WHERE customer_group = 'WHOLESALE'), 210, N'Cần xuất hóa đơn VAT'),
    ('KH-00009', N'Đặng Thu Hà', '0900000009', 'ha@smallbiz.local',
        N'89 Nguyễn Văn Linh, Q.7, TP.HCM',
        (SELECT id FROM customer_group_policies WHERE customer_group = 'VIP'), 1200, N'Khách VIP, mua đều'),
    ('KH-00010', N'Ngô Văn Long', '0900000010', 'long@smallbiz.local',
        N'101 Xa lộ Hà Nội, Q.9, TP.HCM',
        (SELECT id FROM customer_group_policies WHERE customer_group = 'RETAIL'), 0, N'Khách mới, chưa mua')
ON CONFLICT (code) DO NOTHING;

-- Hóa đơn lịch sử cho khách hàng mới (nhiều mức VAT, đủ hình thức thanh toán)
INSERT INTO invoices (code, customer_id, warehouse_id, subtotal, tax_amount, total_amount, payment_method, status, created_by, created_at)
VALUES
    ('HD-TEST-04', (SELECT id FROM customers WHERE code = 'KH-00004'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        2000000, 200000, 2200000, 'CASH', 'COMPLETED',
        (SELECT id FROM users WHERE username = 'admin'), CURRENT_TIMESTAMP - INTERVAL '18 days'),
    ('HD-TEST-05', (SELECT id FROM customers WHERE code = 'KH-00005'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        2250000, 180000, 2430000, 'TRANSFER', 'COMPLETED',
        (SELECT id FROM users WHERE username = 'admin'), CURRENT_TIMESTAMP - INTERVAL '14 days'),
    ('HD-TEST-06', (SELECT id FROM customers WHERE code = 'KH-00006'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        4800000, 384000, 5184000, 'CASH', 'COMPLETED',
        (SELECT id FROM users WHERE username = 'admin'), CURRENT_TIMESTAMP - INTERVAL '12 days'),
    ('HD-TEST-07', (SELECT id FROM customers WHERE code = 'KH-00007'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        1200000, 96000, 1296000, 'TRANSFER', 'COMPLETED',
        (SELECT id FROM users WHERE username = 'admin'), CURRENT_TIMESTAMP - INTERVAL '9 days'),
    ('HD-TEST-08', (SELECT id FROM customers WHERE code = 'KH-00008'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        2550000, 204000, 2754000, 'CASH', 'COMPLETED',
        (SELECT id FROM users WHERE username = 'admin'), CURRENT_TIMESTAMP - INTERVAL '7 days'),
    ('HD-TEST-09', (SELECT id FROM customers WHERE code = 'KH-00009'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        3000000, 300000, 3300000, 'TRANSFER', 'COMPLETED',
        (SELECT id FROM users WHERE username = 'admin'), CURRENT_TIMESTAMP - INTERVAL '4 days'),
    ('HD-TEST-10', (SELECT id FROM customers WHERE code = 'KH-00009'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        1600000, 80000, 1680000, 'CASH', 'COMPLETED',
        (SELECT id FROM users WHERE username = 'admin'), CURRENT_TIMESTAMP - INTERVAL '2 days'),
    ('HD-TEST-11', (SELECT id FROM customers WHERE code = 'KH-00005'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        1000000, 100000, 1100000, 'TRANSFER', 'COMPLETED',
        (SELECT id FROM users WHERE username = 'admin'), CURRENT_TIMESTAMP - INTERVAL '1 day'),
    ('HD-TEST-12', (SELECT id FROM customers WHERE code = 'KH-00004'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        1200000, 96000, 1296000, 'CASH', 'COMPLETED',
        (SELECT id FROM users WHERE username = 'admin'), CURRENT_TIMESTAMP - INTERVAL '8 hours'),
    ('HD-TEST-13', (SELECT id FROM customers WHERE code = 'KH-00007'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        900000, 72000, 972000, 'TRANSFER', 'COMPLETED',
        (SELECT id FROM users WHERE username = 'admin'), CURRENT_TIMESTAMP - INTERVAL '3 days'),
    ('HD-TEST-14', (SELECT id FROM customers WHERE code = 'KH-00008'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        425000, 34000, 459000, 'CASH', 'CANCELLED',
        (SELECT id FROM users WHERE username = 'admin'), CURRENT_TIMESTAMP - INTERVAL '5 days'),
    ('HD-TEST-15', (SELECT id FROM customers WHERE code = 'KH-00010'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        200000, 20000, 220000, 'TRANSFER', 'COMPLETED',
        (SELECT id FROM users WHERE username = 'admin'), CURRENT_TIMESTAMP - INTERVAL '6 days')
ON CONFLICT (code) DO UPDATE SET payment_method = EXCLUDED.payment_method;

INSERT INTO invoice_items (invoice_id, variant_id, quantity, unit_price, tax_category_id, tax_rate, tax_amount, line_total)
SELECT inv.id, pv.id, v.quantity, v.unit_price,
    (SELECT id FROM tax_categories WHERE name = v.tax_name ORDER BY effective_from DESC LIMIT 1),
    v.tax_rate, v.tax_amount, v.line_total
FROM (VALUES
    ('HD-TEST-04', 'TEST-WATER-500', 20, 100000, 'VAT 10%', 10, 200000, 2200000),
    ('HD-TEST-05', 'TEST-TEA-001', 50, 45000, 'VAT 8%', 8, 180000, 2430000),
    ('HD-TEST-06', 'TEST-COFFEE-001', 40, 120000, 'VAT 8%', 8, 384000, 5184000),
    ('HD-TEST-07', 'TEST-COOKIE-001', 20, 60000, 'VAT 8%', 8, 96000, 1296000),
    ('HD-TEST-08', 'TEST-PAPER-A4', 30, 85000, 'VAT 8%', 8, 204000, 2754000),
    ('HD-TEST-09', 'TEST-WATER-500', 30, 100000, 'VAT 10%', 10, 300000, 3300000),
    ('HD-TEST-10', 'TEST-BOOK-001', 20, 80000, 'VAT 5%', 5, 80000, 1680000),
    ('HD-TEST-11', 'TEST-PHONECARD-100', 10, 100000, 'VAT 10%', 10, 100000, 1100000),
    ('HD-TEST-12', 'TEST-COFFEE-001', 10, 120000, 'VAT 8%', 8, 96000, 1296000),
    ('HD-TEST-13', 'TEST-TEA-001', 20, 45000, 'VAT 8%', 8, 72000, 972000),
    ('HD-TEST-14', 'TEST-PAPER-A4', 5, 85000, 'VAT 8%', 8, 34000, 459000),
    ('HD-TEST-15', 'TEST-PHONECARD-100', 2, 100000, 'VAT 10%', 10, 20000, 220000)
) AS v(invoice_code, sku, quantity, unit_price, tax_name, tax_rate, tax_amount, line_total)
JOIN invoices inv ON inv.code = v.invoice_code
JOIN product_variants pv ON pv.sku = v.sku
WHERE NOT EXISTS (
    SELECT 1 FROM invoice_items ii
    WHERE ii.invoice_id = inv.id AND ii.variant_id = pv.id
);

-- Nhà cung cấp: đủ trạng thái, điều khoản thanh toán và dư nợ đầu kỳ
INSERT INTO suppliers (code, name, tax_code, address, phone, email, contact_person, payment_term, opening_balance, status)
VALUES
    ('NCC-00002', N'Công ty CP Thực phẩm Xanh', '0312345679',
        N'KCN VSIP, Thuận An, Bình Dương', '0900000012', 'xanh@smallbiz.local',
        N'Nguyễn Thị Mai', 'NET_30', 0, 'ACTIVE'),
    ('NCC-00003', N'Công ty TNHH Bao bì Sài Gòn', '0312345680',
        N'Lô C3, KCN Tân Tạo, TP.HCM', '0900000013', 'baobi@smallbiz.local',
        N'Trần Quốc Bảo', 'COD', 1500000, 'ACTIVE'),
    ('NCC-00004', N'Nhà phân phối Đồ uống Việt', '0312345681',
        N'120 Nguyễn Thị Minh Khai, Q.3, TP.HCM', '0900000014', 'dovi@smallbiz.local',
        N'Lê Hoàng Nam', 'NET_60', 0, 'ACTIVE'),
    ('NCC-00005', N'Công ty TNHH Vật tư Minh Long', '0312345682',
        N'45 Quang Trung, Gò Vấp, TP.HCM', '0900000015', 'minhlong@smallbiz.local',
        N'Phạm Minh Long', 'NET_30', 0, 'INACTIVE')
ON CONFLICT (code) DO NOTHING;

-- Phiếu nhập: đủ DRAFT / COMPLETED / CANCELLED, UNPAID / PARTIAL / PAID
INSERT INTO purchase_orders (code, supplier_id, warehouse_id, supplier_invoice_no, note, date, due_date,
    subtotal, tax_amount, total_amount, paid_amount, payment_status, status, created_by)
VALUES
    ('PN-TEST-02', (SELECT id FROM suppliers WHERE code = 'NCC-00002'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        'HD-XANH-001', N'Phiếu nháp nhập trà và bánh', CURRENT_DATE - 1, NULL,
        1450000, 116000, 1566000, 0, 'UNPAID', 'DRAFT',
        (SELECT id FROM users WHERE username = 'admin')),
    ('PN-TEST-03', (SELECT id FROM suppliers WHERE code = 'NCC-00004'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        'HD-DOVI-001', N'Phiếu nháp nhập cà phê', CURRENT_DATE, NULL,
        800000, 64000, 864000, 0, 'UNPAID', 'DRAFT',
        (SELECT id FROM users WHERE username = 'admin')),
    ('PN-TEST-04', (SELECT id FROM suppliers WHERE code = 'NCC-00002'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        'HD-XANH-002', N'Nhập trà và bánh quy, đã quá hạn', CURRENT_DATE - 45, CURRENT_DATE - 15,
        4250000, 340000, 4590000, 0, 'UNPAID', 'COMPLETED',
        (SELECT id FROM users WHERE username = 'admin')),
    ('PN-TEST-05', (SELECT id FROM suppliers WHERE code = 'NCC-00003'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        'HD-BAOSG-001', N'Nhập giấy A4, đến hạn hôm nay', CURRENT_DATE - 30, CURRENT_DATE,
        2400000, 192000, 2592000, 0, 'UNPAID', 'COMPLETED',
        (SELECT id FROM users WHERE username = 'admin')),
    ('PN-TEST-06', (SELECT id FROM suppliers WHERE code = 'NCC-00004'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        'HD-DOVI-002', N'Nhập cà phê và nước suối', CURRENT_DATE - 20, CURRENT_DATE + 40,
        4920000, 396000, 5316000, 0, 'UNPAID', 'COMPLETED',
        (SELECT id FROM users WHERE username = 'admin')),
    ('PN-TEST-07', (SELECT id FROM suppliers WHERE code = 'NCC-00002'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        'HD-XANH-003', N'Nhập trà và bánh quy, trả một phần', CURRENT_DATE - 25, CURRENT_DATE + 5,
        3400000, 272000, 3672000, 1000000, 'PARTIAL', 'COMPLETED',
        (SELECT id FROM users WHERE username = 'admin')),
    ('PN-TEST-08', (SELECT id FROM suppliers WHERE code = 'NCC-00003'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        'HD-BAOSG-002', N'Nhập giấy A4, trả một phần', CURRENT_DATE - 15, CURRENT_DATE + 15,
        3600000, 288000, 3888000, 1500000, 'PARTIAL', 'COMPLETED',
        (SELECT id FROM users WHERE username = 'admin')),
    ('PN-TEST-09', (SELECT id FROM suppliers WHERE code = 'NCC-00004'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        'HD-DOVI-003', N'Nhập cà phê và nước suối, trả một phần', CURRENT_DATE - 10, CURRENT_DATE + 50,
        2700000, 222000, 2922000, 922000, 'PARTIAL', 'COMPLETED',
        (SELECT id FROM users WHERE username = 'admin')),
    ('PN-TEST-10', (SELECT id FROM suppliers WHERE code = 'NCC-00002'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        'HD-XANH-004', N'Nhập trà và bánh quy, đã trả đủ', CURRENT_DATE - 60, CURRENT_DATE - 30,
        5100000, 408000, 5508000, 5508000, 'PAID', 'COMPLETED',
        (SELECT id FROM users WHERE username = 'admin')),
    ('PN-TEST-11', (SELECT id FROM suppliers WHERE code = 'NCC-00003'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        'HD-BAOSG-003', N'Nhập giấy, sách và thẻ điện thoại, đã trả đủ', CURRENT_DATE - 50, CURRENT_DATE - 20,
        2175000, 168500, 2343500, 2343500, 'PAID', 'COMPLETED',
        (SELECT id FROM users WHERE username = 'admin')),
    ('PN-TEST-12', (SELECT id FROM suppliers WHERE code = 'NCC-00004'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        'HD-DOVI-004', N'Phiếu nhập bị hủy', CURRENT_DATE - 5, NULL,
        1600000, 128000, 1728000, 0, 'UNPAID', 'CANCELLED',
        (SELECT id FROM users WHERE username = 'admin')),
    ('PN-TEST-13', (SELECT id FROM suppliers WHERE code = 'NCC-00004'),
        (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
        'HD-DOVI-005', N'Nhập cà phê nhân xuất khẩu, thuế 0%', CURRENT_DATE - 35, CURRENT_DATE + 25,
        10000000, 0, 10000000, 0, 'UNPAID', 'COMPLETED',
        (SELECT id FROM users WHERE username = 'admin'))
ON CONFLICT (code) DO NOTHING;

INSERT INTO purchase_order_items (purchase_order_id, variant_id, quantity, unit_cost, tax_category_id, tax_rate, tax_amount, line_total)
SELECT po.id, pv.id, v.quantity, v.unit_cost,
    (SELECT id FROM tax_categories WHERE name = v.tax_name ORDER BY effective_from DESC LIMIT 1),
    v.tax_rate, v.tax_amount, v.line_total
FROM (VALUES
    ('PN-TEST-02', 'TEST-TEA-001', 30, 25000, 'VAT 8%', 8, 60000, 810000),
    ('PN-TEST-02', 'TEST-COOKIE-001', 20, 35000, 'VAT 8%', 8, 56000, 756000),
    ('PN-TEST-03', 'TEST-COFFEE-001', 10, 80000, 'VAT 8%', 8, 64000, 864000),
    ('PN-TEST-04', 'TEST-TEA-001', 100, 25000, 'VAT 8%', 8, 200000, 2700000),
    ('PN-TEST-04', 'TEST-COOKIE-001', 50, 35000, 'VAT 8%', 8, 140000, 1890000),
    ('PN-TEST-05', 'TEST-PAPER-A4', 40, 60000, 'VAT 8%', 8, 192000, 2592000),
    ('PN-TEST-06', 'TEST-COFFEE-001', 60, 80000, 'VAT 8%', 8, 384000, 5184000),
    ('PN-TEST-06', 'TEST-WATER-500', 20, 6000, 'VAT 10%', 10, 12000, 132000),
    ('PN-TEST-07', 'TEST-TEA-001', 80, 25000, 'VAT 8%', 8, 160000, 2160000),
    ('PN-TEST-07', 'TEST-COOKIE-001', 40, 35000, 'VAT 8%', 8, 112000, 1512000),
    ('PN-TEST-08', 'TEST-PAPER-A4', 60, 60000, 'VAT 8%', 8, 288000, 3888000),
    ('PN-TEST-09', 'TEST-COFFEE-001', 30, 80000, 'VAT 8%', 8, 192000, 2592000),
    ('PN-TEST-09', 'TEST-WATER-500', 50, 6000, 'VAT 10%', 10, 30000, 330000),
    ('PN-TEST-10', 'TEST-TEA-001', 120, 25000, 'VAT 8%', 8, 240000, 3240000),
    ('PN-TEST-10', 'TEST-COOKIE-001', 60, 35000, 'VAT 8%', 8, 168000, 2268000),
    ('PN-TEST-11', 'TEST-PAPER-A4', 20, 60000, 'VAT 8%', 8, 96000, 1296000),
    ('PN-TEST-11', 'TEST-BOOK-001', 10, 50000, 'VAT 5%', 5, 25000, 525000),
    ('PN-TEST-11', 'TEST-PHONECARD-100', 5, 95000, 'VAT 10%', 10, 47500, 522500),
    ('PN-TEST-12', 'TEST-COFFEE-001', 20, 80000, 'VAT 8%', 8, 128000, 1728000),
    ('PN-TEST-13', 'TEST-COFFEE-EXPORT', 2, 5000000, 'VAT 0%', 0, 0, 10000000)
) AS v(po_code, sku, quantity, unit_cost, tax_name, tax_rate, tax_amount, line_total)
JOIN purchase_orders po ON po.code = v.po_code
JOIN product_variants pv ON pv.sku = v.sku
WHERE NOT EXISTS (
    SELECT 1 FROM purchase_order_items poi
    WHERE poi.purchase_order_id = po.id AND poi.variant_id = pv.id
);

-- Phiếu chi nhà cung cấp: trả nợ đầu kỳ và trả theo phiếu nhập
INSERT INTO supplier_payments (code, supplier_id, amount, payment_method, payment_date, note, kind, created_by)
VALUES
    ('PC-TEST-02', (SELECT id FROM suppliers WHERE code = 'NCC-00003'),
        500000, 'TRANSFER', CURRENT_DATE - 40, N'Trả nợ đầu kỳ còn lại', 'OPENING',
        (SELECT id FROM users WHERE username = 'admin')),
    ('PC-TEST-03', (SELECT id FROM suppliers WHERE code = 'NCC-00002'),
        1000000, 'TRANSFER', CURRENT_DATE - 20, N'Thanh toán đợt 1 PN-TEST-07', 'ORDER',
        (SELECT id FROM users WHERE username = 'admin')),
    ('PC-TEST-04', (SELECT id FROM suppliers WHERE code = 'NCC-00003'),
        1500000, 'CASH', CURRENT_DATE - 12, N'Thanh toán PN-TEST-08', 'ORDER',
        (SELECT id FROM users WHERE username = 'admin')),
    ('PC-TEST-05', (SELECT id FROM suppliers WHERE code = 'NCC-00004'),
        922000, 'TRANSFER', CURRENT_DATE - 8, N'Thanh toán một phần PN-TEST-09', 'ORDER',
        (SELECT id FROM users WHERE username = 'admin')),
    ('PC-TEST-06', (SELECT id FROM suppliers WHERE code = 'NCC-00002'),
        5508000, 'TRANSFER', CURRENT_DATE - 35, N'Thanh toán đủ PN-TEST-10', 'ORDER',
        (SELECT id FROM users WHERE username = 'admin')),
    ('PC-TEST-07', (SELECT id FROM suppliers WHERE code = 'NCC-00003'),
        2343500, 'CASH', CURRENT_DATE - 25, N'Thanh toán đủ PN-TEST-11', 'ORDER',
        (SELECT id FROM users WHERE username = 'admin'))
ON CONFLICT (code) DO NOTHING;

INSERT INTO supplier_payment_allocations (payment_id, purchase_order_id, amount)
SELECT sp.id, po.id, v.amount
FROM (VALUES
    ('PC-TEST-03', 'PN-TEST-07', 1000000),
    ('PC-TEST-04', 'PN-TEST-08', 1500000),
    ('PC-TEST-05', 'PN-TEST-09', 922000),
    ('PC-TEST-06', 'PN-TEST-10', 5508000),
    ('PC-TEST-07', 'PN-TEST-11', 2343500)
) AS v(payment_code, po_code, amount)
JOIN supplier_payments sp ON sp.code = v.payment_code
JOIN purchase_orders po ON po.code = v.po_code
WHERE NOT EXISTS (
    SELECT 1 FROM supplier_payment_allocations spa
    WHERE spa.payment_id = sp.id AND spa.purchase_order_id = po.id
);

-- =====================================================================
-- SEED QUY TẮC LƯƠNG CHUẨN LUẬT (19 key = mặc định payroll.*)
-- Căn cứ: BLLĐ 2019; NĐ 293/2025/NĐ-CP; Luật BHXH/BHYT; Luật Việc làm;
-- Luật TNCN 109/2025/QH15; NQ 110/2025/UBTVQH15; NĐ 253/2026/NĐ-CP.
-- =====================================================================
INSERT INTO salary_rules (rule_type, rule_key, rule_value, unit, effective_from, description)
VALUES
    -- Lương tối thiểu vùng: NĐ 293/2025/NĐ-CP, hiệu lực 01/01/2026
    ('MINIMUM_WAGE', 'MINIMUM_WAGE_I', 5310000, 'VND', '2026-01-01',
        'Lương tối thiểu vùng I theo NĐ 293/2025/NĐ-CP'),
    ('MINIMUM_WAGE', 'MINIMUM_WAGE_II', 4730000, 'VND', '2026-01-01',
        'Lương tối thiểu vùng II theo NĐ 293/2025/NĐ-CP'),
    ('MINIMUM_WAGE', 'MINIMUM_WAGE_III', 4140000, 'VND', '2026-01-01',
        'Lương tối thiểu vùng III theo NĐ 293/2025/NĐ-CP'),
    ('MINIMUM_WAGE', 'MINIMUM_WAGE_IV', 3700000, 'VND', '2026-01-01',
        'Lương tối thiểu vùng IV theo NĐ 293/2025/NĐ-CP'),

    -- Bảo hiểm: NLĐ đóng BHXH 8% + BHYT 1,5% + BHTN 1%
    ('INSURANCE', 'INSURANCE_BHXH_BHYT_RATE', 0.095, 'RATE', '2026-01-01',
        'NLĐ đóng BHXH 8% + BHYT 1,5% theo Luật BHXH, Luật BHYT'),
    ('INSURANCE', 'INSURANCE_BHTN_RATE', 0.01, 'RATE', '2026-01-01',
        'NLĐ đóng BHTN 1% theo Luật Việc làm'),
    ('INSURANCE', 'INSURANCE_FLOOR', 2530000, 'VND', '2026-07-01',
        'Mức tham chiếu 2.530.000 đ/tháng từ 01/07/2026'),
    ('INSURANCE', 'INSURANCE_BHXH_BHYT_CAP', 50600000, 'VND', '2026-07-01',
        'Trần BHXH/BHYT = 20 lần mức tham chiếu = 50.600.000 đ/tháng'),
    ('INSURANCE', 'INSURANCE_BHTN_CAP_MULTIPLIER', 20, 'MULTIPLIER', '2026-01-01',
        'Trần BHTN = 20 lần lương tối thiểu vùng'),
    ('INSURANCE', 'INSURANCE_UNPAID_DAYS_NO_INSURANCE', 14, 'DAYS', '2026-01-01',
        'Nghỉ không lương từ 14 ngày làm việc trở lên thì tháng đó không đóng BH'),

    -- Thuế TNCN: Luật 109/2025/QH15, hiệu lực 01/07/2026
    ('TAX', 'TAX_SELF_DEDUCTION', 15500000, 'VND', '2026-07-01',
        'Giảm trừ gia cảnh bản thân 15,5 triệu đ/tháng (NQ 110/2025/UBTVQH15)'),
    ('TAX', 'TAX_DEPENDENT_DEDUCTION', 6200000, 'VND', '2026-07-01',
        'Giảm trừ gia cảnh 6,2 triệu đ/tháng cho mỗi người phụ thuộc'),
    ('TAX', 'TAX_PROBATION_THRESHOLD', 5000000, 'VND', '2026-07-01',
        'Ngưỡng chi trả 5 triệu đ/lần để khấu trừ thuế thử việc (NĐ 253/2026/NĐ-CP)'),
    ('TAX', 'TAX_PROBATION_RATE', 0.10, 'RATE', '2026-07-01',
        'Tỷ lệ khấu trừ thuế thử việc 10% (NĐ 253/2026/NĐ-CP)'),
    ('TAX', 'TAX_MAX_OTHER_DEDUCTION_RATE', 0.30, 'RATE', '2026-07-01',
        'Khấu trừ khác tối đa 30% phần còn lại sau bảo hiểm và thuế (BLLĐ Đ.102)'),

    -- Làm thêm giờ: BLLĐ 2019, Đ.98
    ('OVERTIME', 'OVERTIME_NORMAL_RATE', 1.5, 'MULTIPLIER', '2021-01-01',
        'Làm thêm ngày thường: 150% (BLLĐ 2019, Đ.98)'),
    ('OVERTIME', 'OVERTIME_WEEKLY_REST_RATE', 2, 'MULTIPLIER', '2021-01-01',
        'Làm thêm ngày nghỉ hằng tuần: 200% (BLLĐ 2019, Đ.98)'),
    ('OVERTIME', 'OVERTIME_HOLIDAY_RATE', 3, 'MULTIPLIER', '2021-01-01',
        'Làm thêm ngày lễ, Tết: 300% (BLLĐ 2019, Đ.98)'),

    -- Thời gian làm việc
    ('WORK', 'WORK_HOURS_PER_DAY', 8, 'HOURS', '2021-01-01',
        'Một ngày công chuẩn = 8 giờ (BLLĐ 2019)')
ON CONFLICT (rule_type, rule_key, effective_from) DO NOTHING;

-- Quy tắc thuế TNCN trước 01/07/2026 (để tính lại kỳ cũ đúng luật cũ).
-- Từ 01/07/2026 dùng các dòng TAX_* phía trên (giảm trừ 15,5tr/6,2tr, thử việc 5tr).
INSERT INTO salary_rules (rule_type, rule_key, rule_value, unit, effective_from, effective_to, description)
VALUES
    ('TAX', 'TAX_SELF_DEDUCTION', 11000000, 'VND', '2020-07-01', '2026-06-30',
        'Giảm trừ gia cảnh bản thân 11 triệu đ/tháng (NQ 954/2020/UBTVQH14)'),
    ('TAX', 'TAX_DEPENDENT_DEDUCTION', 4400000, 'VND', '2020-07-01', '2026-06-30',
        'Giảm trừ gia cảnh 4,4 triệu đ/tháng cho mỗi người phụ thuộc (NQ 954/2020/UBTVQH14)'),
    ('TAX', 'TAX_PROBATION_THRESHOLD', 2000000, 'VND', '2020-07-01', '2026-06-30',
        'Ngưỡng chi trả 2 triệu đ/lần để khấu trừ thuế thử việc (Thông tư 111/2013/TT-BTC)'),
    ('TAX', 'TAX_PROBATION_RATE', 0.10, 'RATE', '2020-07-01', '2026-06-30',
        'Tỷ lệ khấu trừ thuế thử việc 10% (Thông tư 111/2013/TT-BTC)'),
    ('TAX', 'TAX_MAX_OTHER_DEDUCTION_RATE', 0.30, 'RATE', '2021-01-01', '2026-06-30',
        'Khấu trừ khác tối đa 30% phần còn lại sau bảo hiểm và thuế (BLLĐ 2019, Đ.102)')
ON CONFLICT (rule_type, rule_key, effective_from) DO NOTHING;

-- Biểu thuế TNCN lũy tiến từng phần theo thời gian.
-- Trước 01/07/2026: 7 bậc quy định tại Luật thuế TNCN (mốc 5/10/18/32/52/80tr).
-- Từ 01/07/2026: 5 bậc quy định tại Luật 109/2025/QH15 (mốc 10/30/60/100tr).
INSERT INTO tax_policies (name, effective_from, effective_to, description)
VALUES
    ('Biểu thuế TNCN 2020–2026', '2020-07-01', '2026-06-30',
        'Biểu thuế 7 bậc áp dụng đến hết ngày 30/06/2026'),
    ('Biểu thuế TNCN từ 01/07/2026', '2026-07-01', NULL,
        'Biểu thuế 5 bậc áp dụng từ ngày 01/07/2026 (Luật 109/2025/QH15)')
ON CONFLICT (effective_from) DO NOTHING;

WITH policy AS (
    SELECT id FROM tax_policies WHERE effective_from = '2020-07-01'
), brackets(bracket_order, lower_bound, upper_bound, rate) AS (
    VALUES
        (1, 0, 5000000, 0.05),
        (2, 5000000, 10000000, 0.10),
        (3, 10000000, 18000000, 0.15),
        (4, 18000000, 32000000, 0.20),
        (5, 32000000, 52000000, 0.25),
        (6, 52000000, 80000000, 0.30),
        (7, 80000000, NULL, 0.35)
)
INSERT INTO tax_brackets (tax_policy_id, bracket_order, lower_bound, upper_bound, rate)
SELECT p.id, b.bracket_order, b.lower_bound, b.upper_bound, b.rate
FROM policy p CROSS JOIN brackets b
ON CONFLICT (tax_policy_id, bracket_order) DO NOTHING;

WITH policy AS (
    SELECT id FROM tax_policies WHERE effective_from = '2026-07-01'
), brackets(bracket_order, lower_bound, upper_bound, rate) AS (
    VALUES
        (1, 0, 10000000, 0.05),
        (2, 10000000, 30000000, 0.10),
        (3, 30000000, 60000000, 0.20),
        (4, 60000000, 100000000, 0.30),
        (5, 100000000, NULL, 0.35)
)
INSERT INTO tax_brackets (tax_policy_id, bracket_order, lower_bound, upper_bound, rate)
SELECT p.id, b.bracket_order, b.lower_bound, b.upper_bound, b.rate
FROM policy p CROSS JOIN brackets b
ON CONFLICT (tax_policy_id, bracket_order) DO NOTHING;

-- =====================================================================
-- SEED PHỤC VỤ TEST API NHÂN VIÊN / CHẤM CÔNG / NGHỈ PHÉP (dev only)
-- =====================================================================

-- Nhân viên mẫu, liên kết với tài khoản hr01 và ketoan01 để test chấm công/nghỉ phép.
INSERT INTO employees (code, user_id, full_name, dob, gender, phone, email, department, position,
    contract_type, start_date, base_salary, dependents_count, insurance_salary, leave_balance)
SELECT 'NV-00001', u.id, N'Nguyễn Thị Hồng', '1995-05-12', 'FEMALE', '0912345678',
    'hr01@smallbiz.local', N'Nhân sự', N'Chuyên viên nhân sự', 'INDEFINITE', '2024-01-02',
    15000000, 1, 15000000, 12
FROM users u WHERE u.username = 'hr01'
  AND NOT EXISTS (SELECT 1 FROM employees WHERE code = 'NV-00001');

INSERT INTO employees (code, user_id, full_name, dob, gender, phone, email, department, position,
    contract_type, start_date, base_salary, dependents_count, insurance_salary, leave_balance)
SELECT 'NV-00002', u.id, N'Trần Văn Kế', '1992-09-20', 'MALE', '0912345679',
    'ketoan01@smallbiz.local', N'Kế toán', N'Kế toán viên', 'INDEFINITE', '2023-06-15',
    18000000, 0, 18000000, 12
FROM users u WHERE u.username = 'ketoan01'
  AND NOT EXISTS (SELECT 1 FROM employees WHERE code = 'NV-00002');

INSERT INTO employees (code, full_name, dob, gender, phone, email, department, position,
    contract_type, start_date, base_salary, dependents_count, insurance_salary, leave_balance)
VALUES ('NV-00003', N'Lê Thị Mai', '1998-03-08', 'FEMALE', '0912345680',
    'mai@smallbiz.local', N'Bán hàng', N'Nhân viên bán hàng', 'PROBATION', '2025-09-01',
    9000000, 0, 9000000, 12)
ON CONFLICT (code) DO NOTHING;

-- Bảng chấm công tháng hiện tại (2026-10) và tháng 2026-09 kèm ngày lễ mẫu
-- Nghỉ hằng tuần mặc định là Chủ nhật, nên ngày công chuẩn = số ngày không phải Chủ nhật.
INSERT INTO attendance_months (period, standard_days, holidays_json)
VALUES
    ('2026-09', 26, '[{"date":"2026-09-02","name":"Quốc khánh"},{"date":"2026-09-03","name":"Quốc khánh (ngày liền kề)"}]'),
    ('2026-10', 27, '[{"date":"2026-10-10","name":"Ngày Giải phóng Thủ đô"}]')
ON CONFLICT (period) DO UPDATE
SET holidays_json = EXCLUDED.holidays_json,
    standard_days = EXCLUDED.standard_days
WHERE attendance_months.holidays_json = '[]'
  AND attendance_months.standard_days = 22;

-- NV-00002 nghỉ phép 1 ngày + vắng 1 ngày
INSERT INTO attendances (employee_id, work_date, work_amount, ot_hours, status)
SELECT e.id, '2026-10-06'::date, 0, 0, 'LEAVE'
FROM employees e WHERE e.code = 'NV-00002'
  AND NOT EXISTS (SELECT 1 FROM attendances a WHERE a.employee_id = e.id AND a.work_date = '2026-10-06'::date);

INSERT INTO attendances (employee_id, work_date, work_amount, ot_hours, status)
SELECT e.id, '2026-10-07'::date, 0, 0, 'ABSENT'
FROM employees e WHERE e.code = 'NV-00002'
  AND NOT EXISTS (SELECT 1 FROM attendances a WHERE a.employee_id = e.id AND a.work_date = '2026-10-07'::date);

-- Dọn dữ liệu chấm công tương lai do lần seed trước (nếu chạy lại trên DB cũ)
DELETE FROM attendances
WHERE work_date > CURRENT_DATE
  AND employee_id IN (SELECT id FROM employees WHERE code IN ('NV-00001', 'NV-00002', 'NV-00003'));

-- Ngày lễ 2026-10-10: mọi nhân viên đang làm được tính 1 công hưởng nguyên lương
INSERT INTO attendances (employee_id, work_date, work_amount, ot_hours, status)
SELECT e.id, '2026-10-10'::date, 1, 0, 'HOLIDAY'
FROM employees e
WHERE e.code IN ('NV-00001', 'NV-00002', 'NV-00003')
  AND '2026-10-10'::date <= CURRENT_DATE
  AND NOT EXISTS (SELECT 1 FROM attendances a WHERE a.employee_id = e.id AND a.work_date = '2026-10-10'::date);

-- Chấm công mẫu cho các ngày làm việc đã qua trong tháng 2026-10 (nghỉ Chủ nhật)
INSERT INTO attendances (employee_id, work_date, work_amount, ot_hours, status)
SELECT e.id, d::date, 1,
    CASE WHEN e.code = 'NV-00001' AND d::date IN ('2026-10-02'::date, '2026-10-09'::date) THEN 2 ELSE 0 END,
    'PRESENT'
FROM employees e
CROSS JOIN generate_series('2026-10-01'::date, LEAST('2026-10-31'::date, CURRENT_DATE), '1 day') AS d
WHERE e.code IN ('NV-00001', 'NV-00002', 'NV-00003')
  AND EXTRACT(ISODOW FROM d) <> 7
  AND NOT EXISTS (SELECT 1 FROM attendances a WHERE a.employee_id = e.id AND a.work_date = d::date);

-- Chấm công mẫu tháng 2026-09 (nghỉ Chủ nhật, ngày lễ vẫn tính công)
INSERT INTO attendances (employee_id, work_date, work_amount, ot_hours, status)
SELECT e.id, d::date, 1,
    CASE WHEN e.code = 'NV-00001' AND d::date = '2026-09-18'::date THEN 1.5 ELSE 0 END,
    CASE WHEN d::date IN ('2026-09-02'::date, '2026-09-03'::date) THEN 'HOLIDAY' ELSE 'PRESENT' END
FROM employees e
CROSS JOIN generate_series('2026-09-01'::date, '2026-09-30'::date, '1 day') AS d
WHERE e.code IN ('NV-00001', 'NV-00002', 'NV-00003')
  AND EXTRACT(ISODOW FROM d) <> 7
  AND NOT EXISTS (SELECT 1 FROM attendances a WHERE a.employee_id = e.id AND a.work_date = d::date);

-- Đơn nghỉ phép mẫu cho NV-00001 (chờ duyệt)
INSERT INTO leave_requests (employee_id, leave_type, start_date, end_date, reason, status, requested_by)
SELECT e.id, 'ANNUAL', '2026-10-20', '2026-10-22', N'Nghỉ phép năm', 'PENDING', u.id
FROM employees e JOIN users u ON u.username = 'hr01'
WHERE e.code = 'NV-00001'
  AND NOT EXISTS (
        SELECT 1 FROM leave_requests lr
        WHERE lr.employee_id = e.id AND lr.start_date = '2026-10-20' AND lr.end_date = '2026-10-22'
  );

-- Đơn nghỉ phép mẫu cho NV-00002 (đã duyệt) và NV-00003 (từ chối)
INSERT INTO leave_requests (employee_id, leave_type, start_date, end_date, reason, status, requested_by, approved_by)
SELECT e.id, 'ANNUAL', '2026-10-06', '2026-10-06', N'Việc gia đình', 'APPROVED', u.id, a.id
FROM employees e
JOIN users u ON u.username = 'ketoan01'
JOIN users a ON a.username = 'hr01'
WHERE e.code = 'NV-00002'
  AND NOT EXISTS (
        SELECT 1 FROM leave_requests lr
        WHERE lr.employee_id = e.id AND lr.start_date = '2026-10-06' AND lr.end_date = '2026-10-06'
  );

INSERT INTO leave_requests (employee_id, leave_type, start_date, end_date, reason, status, requested_by, reject_reason)
SELECT e.id, 'SICK', '2026-10-15', '2026-10-16', N'Khám bệnh', 'REJECTED', u.id, N'Thiếu giấy xác nhận của bác sĩ'
FROM employees e JOIN users u ON u.username = 'khovu01'
WHERE e.code = 'NV-00003'
  AND NOT EXISTS (
        SELECT 1 FROM leave_requests lr
        WHERE lr.employee_id = e.id AND lr.start_date = '2026-10-15' AND lr.end_date = '2026-10-16'
  );

-- =====================================================================
-- SEED PHIẾU KIỂM KÊ KHO (UC08 - dev only)
-- =====================================================================
-- Phủ đủ 4 trạng thái DRAFT / PENDING_APPROVAL / APPROVED / REJECTED.
-- Mã phiếu theo format backend sinh: KK_yyyyMMdd_###.
-- Phiếu APPROVED có chênh lệch bằng 0 nên không cần seed stock_movements điều chỉnh.
INSERT INTO stocktakes (code, warehouse_id, stocktake_date, status, note, reject_reason, created_by, approved_by, created_at, updated_at)
VALUES
    ('KK_20261020_001', (SELECT id FROM warehouses WHERE is_default = true LIMIT 1), DATE '2026-10-20', 'DRAFT',
        N'Kiểm kê định kỳ đầu tuần', NULL, (SELECT id FROM users WHERE username = 'nhankien'), NULL,
        TIMESTAMP '2026-10-20 08:30:00', TIMESTAMP '2026-10-20 08:30:00'),
    ('KK_20261021_001', (SELECT id FROM warehouses WHERE is_default = true LIMIT 1), DATE '2026-10-21', 'PENDING_APPROVAL',
        N'Kiểm kê đột xuất quầy bán lẻ', NULL, (SELECT id FROM users WHERE username = 'nhankien'), NULL,
        TIMESTAMP '2026-10-21 09:15:00', TIMESTAMP '2026-10-21 09:15:00'),
    ('KK_20261022_001', (SELECT id FROM warehouses WHERE is_default = true LIMIT 1), DATE '2026-10-22', 'APPROVED',
        N'Kiểm kê định kỳ tháng 10, không phát hiện chênh lệch',
        NULL, (SELECT id FROM users WHERE username = 'nhankien'), (SELECT id FROM users WHERE username = 'admin'),
        TIMESTAMP '2026-10-22 14:00:00', TIMESTAMP '2026-10-22 15:00:00'),
    ('KK_20261023_001', (SELECT id FROM warehouses WHERE is_default = true LIMIT 1), DATE '2026-10-23', 'REJECTED',
        N'Kiểm kê cuối tuần', N'Số đếm chưa khớp với biên bản kiểm kê, đề nghị kiểm tra lại.',
        (SELECT id FROM users WHERE username = 'khovu01'), (SELECT id FROM users WHERE username = 'admin'),
        TIMESTAMP '2026-10-23 16:45:00', TIMESTAMP '2026-10-23 17:15:00')
ON CONFLICT (code) DO NOTHING;

-- Chi tiết kiểm kê: mỗi phiếu có đủ 8 biến thể để test lọc theo nhóm sản phẩm.
-- DRAFT cố ý để trống một số dòng; REJECTED/PENDING có đủ số đếm và chênh lệch.
INSERT INTO stocktake_items (stocktake_id, variant_id, system_quantity, actual_quantity, difference)
SELECT st.id, pv.id, v.system_quantity, v.actual_quantity,
    COALESCE(v.actual_quantity - v.system_quantity, 0)
FROM (VALUES
    -- DRAFT: đã đếm 4/8 biến thể
    ('KK_20261020_001', 'TEST-WATER-500', 120.000, 118.000),
    ('KK_20261020_001', 'TEST-TEA-001', 80.000, 80.000),
    ('KK_20261020_001', 'TEST-COFFEE-001', 45.000, NULL),
    ('KK_20261020_001', 'TEST-COOKIE-001', 0.000, 0.000),
    ('KK_20261020_001', 'TEST-PAPER-A4', 250.000, NULL),
    ('KK_20261020_001', 'TEST-BOOK-001', 60.000, 59.000),
    ('KK_20261020_001', 'TEST-PHONECARD-100', 500.000, NULL),
    ('KK_20261020_001', 'TEST-COFFEE-EXPORT', 12.000, NULL),

    -- PENDING_APPROVAL: đã nhập đủ, có cả chênh lệch tăng và giảm
    ('KK_20261021_001', 'TEST-WATER-500', 120.000, 119.000),
    ('KK_20261021_001', 'TEST-TEA-001', 80.000, 78.000),
    ('KK_20261021_001', 'TEST-COFFEE-001', 45.000, 45.000),
    ('KK_20261021_001', 'TEST-COOKIE-001', 0.000, 2.000),
    ('KK_20261021_001', 'TEST-PAPER-A4', 250.000, 248.000),
    ('KK_20261021_001', 'TEST-BOOK-001', 60.000, 60.000),
    ('KK_20261021_001', 'TEST-PHONECARD-100', 500.000, 499.000),
    ('KK_20261021_001', 'TEST-COFFEE-EXPORT', 12.000, 11.000),

    -- APPROVED: tồn hệ thống khớp số đếm, chênh lệch = 0
    ('KK_20261022_001', 'TEST-WATER-500', 110.000, 110.000),
    ('KK_20261022_001', 'TEST-TEA-001', 70.000, 70.000),
    ('KK_20261022_001', 'TEST-COFFEE-001', 40.000, 40.000),
    ('KK_20261022_001', 'TEST-COOKIE-001', 5.000, 5.000),
    ('KK_20261022_001', 'TEST-PAPER-A4', 240.000, 240.000),
    ('KK_20261022_001', 'TEST-BOOK-001', 55.000, 55.000),
    ('KK_20261022_001', 'TEST-PHONECARD-100', 480.000, 480.000),
    ('KK_20261022_001', 'TEST-COFFEE-EXPORT', 10.000, 10.000),

    -- REJECTED: có số đếm nhưng bị từ chối, có thể sửa và gửi duyệt lại
    ('KK_20261023_001', 'TEST-WATER-500', 130.000, 128.000),
    ('KK_20261023_001', 'TEST-TEA-001', 75.000, 76.000),
    ('KK_20261023_001', 'TEST-COFFEE-001', 50.000, 49.000),
    ('KK_20261023_001', 'TEST-COOKIE-001', 4.000, 4.000),
    ('KK_20261023_001', 'TEST-PAPER-A4', 260.000, 260.000),
    ('KK_20261023_001', 'TEST-BOOK-001', 65.000, 66.000),
    ('KK_20261023_001', 'TEST-PHONECARD-100', 520.000, 518.000),
    ('KK_20261023_001', 'TEST-COFFEE-EXPORT', 15.000, 14.000)
) AS v(stocktake_code, sku, system_quantity, actual_quantity)
JOIN stocktakes st ON st.code = v.stocktake_code
JOIN product_variants pv ON pv.sku = v.sku AND pv.is_deleted = false
WHERE NOT EXISTS (
    SELECT 1 FROM stocktake_items sti
    WHERE sti.stocktake_id = st.id AND sti.variant_id = pv.id
);
-- Giao dịch ngân hàng mẫu cho màn hình đối soát (webhook SePay demo)
-- Dùng txn_id cố định + ON CONFLICT để chạy lại seed không bị nhân đôi.
INSERT INTO bank_transactions
    (txn_id, reference_code, account_number, amount, content, payment_code, bank_time, status, matched_invoice_id, note)
VALUES
    ('SEPAY-DEMO-001', 'FT2601DEMO01', '0123456789', 1296000,
        N'HD-TEST-07 thanh toan don hang', 'HD-TEST-07', CURRENT_TIMESTAMP - INTERVAL '2 hours',
        'MATCHED', (SELECT id FROM invoices WHERE code = 'HD-TEST-07'), N'Đối soát tự động từ mã thanh toán'),
    ('SEPAY-DEMO-002', 'FT2601DEMO02', '0123456789', 3300000,
        N'HD-TEST-09 chuyen khoan', 'HD-TEST-09', CURRENT_TIMESTAMP - INTERVAL '5 hours',
        'UNMATCHED', NULL, NULL),
    ('SEPAY-DEMO-003', 'FT2601DEMO03', '0123456789', 1150000,
        N'HD-TEST-11 thanh toan', 'HD-TEST-11', CURRENT_TIMESTAMP - INTERVAL '1 day',
        'AMOUNT_MISMATCH', (SELECT id FROM invoices WHERE code = 'HD-TEST-11'), N'Khách chuyển thừa 50.000đ'),
    ('SEPAY-DEMO-004', 'FT2601DEMO04', '0123456789', 972000,
        N'HD-TEST-13 - don het han', 'HD-TEST-13', CURRENT_TIMESTAMP - INTERVAL '2 days',
        'NEEDS_REFUND', (SELECT id FROM invoices WHERE code = 'HD-TEST-13'), N'Tiền về sau khi đơn hết hạn'),
    ('SEPAY-DEMO-005', 'FT2601DEMO05', '0123456789', 220000,
        N'HD-TEST-15 chuyen khoan', 'HD-TEST-15', CURRENT_TIMESTAMP - INTERVAL '3 days',
        'REFUNDED', (SELECT id FROM invoices WHERE code = 'HD-TEST-15'), N'Đã hoàn tiền cho khách')
ON CONFLICT (txn_id) DO NOTHING;

-- =====================================================================
-- SEED DASHBOARD UC20 (dev only)
-- =====================================================================
-- Gộp từ seed-dashboard-uc20.sql để chỉ còn một file seed duy nhất.
-- Mọi mã đều prefix DASH- và mọi INSERT đều có guard để chạy lại an toàn.

-- 1. Nhân viên: 2 đang làm + 1 đã nghỉ 20/09/2026 (để test loại trừ khỏi lương tháng 10)
INSERT INTO employees (code, full_name, contract_type, start_date, end_date, base_salary, id_number, phone)
VALUES
    ('NV-DASH-01', 'Nguyen Van Dashboard', 'FIXED_TERM', '2025-01-01', NULL, 12000000, 'DASH001', '0900000001'),
    ('NV-DASH-02', 'Tran Thi Test', 'INDEFINITE', '2026-09-15', NULL, 8000000, 'DASH002', '0900000002'),
    ('NV-DASH-03', 'Le Van Nghi', 'FIXED_TERM', '2025-06-01', '2026-09-20', 10000000, 'DASH003', '0900000003')
ON CONFLICT (code) DO NOTHING;

-- 2. Bảng lương tháng 10/2026 đã chốt (staff-cost dùng số này; tháng 9 không có -> test fallback tạm tính)
INSERT INTO payrolls (employee_id, period, base_salary, standard_days, work_days,
                      attendance_salary, ot_hours, ot_amount, allowance, bonus_amount,
                      total_income, insurance_base, insurance_deduction, taxable_income,
                      pit_amount, other_deduction, net_salary, status)
VALUES
    ((SELECT id FROM employees WHERE code = 'NV-DASH-01'), '2026-10', 12000000, 26, 26,
     12000000, 0, 500000, 1000000, 0,
     13500000, 12000000, 1260000, 0,
     0, 0, 12240000, 'APPROVED'),
    ((SELECT id FROM employees WHERE code = 'NV-DASH-02'), '2026-10', 8000000, 26, 26,
     8000000, 0, 0, 500000, 0,
     8500000, 8000000, 840000, 0,
     0, 0, 7660000, 'APPROVED')
ON CONFLICT DO NOTHING;

-- 3. Biến thể sắp hết (tồn 5 < min 20) để test widget low-stock
INSERT INTO products (name, category_id, unit, tax_category_id)
SELECT 'Tra sua', (SELECT id FROM categories WHERE name = 'Do uong'), 'ly',
    (SELECT id FROM tax_categories WHERE name = 'VAT 10%' ORDER BY effective_from DESC LIMIT 1)
WHERE NOT EXISTS (SELECT 1 FROM products WHERE name = 'Tra sua');

INSERT INTO product_variants (product_id, sku, variant_name, cost_price, sale_price, minimum_stock)
SELECT p.id, 'DASH-TEA-350', 'Ly 350ml', 8000, 15000, 20
FROM products p WHERE p.name = 'Tra sua' LIMIT 1
ON CONFLICT (sku) DO NOTHING;

-- 4. Nhập kho seed (bù tồn âm do test UC khác để lại + hàng cho biến thể mới)
INSERT INTO stock_movements (variant_id, warehouse_id, type, quantity, reference_type, note, created_by)
SELECT v.id, w.id, 'IN', q.qty, 'SEED', 'Seed test UC20 dashboard', u.id
FROM (VALUES ('TEST-WATER-500', 2000), ('DASH-TEA-350', 5)) AS q(sku, qty)
JOIN product_variants v ON v.sku = q.sku
CROSS JOIN (SELECT id FROM warehouses WHERE is_default = true LIMIT 1) w
CROSS JOIN (SELECT id FROM users WHERE username = 'admin' LIMIT 1) u
WHERE NOT EXISTS (
    SELECT 1 FROM stock_movements sm
    WHERE sm.variant_id = v.id AND sm.reference_type = 'SEED' AND sm.note = 'Seed test UC20 dashboard'
);

-- 5. Hóa đơn bán hôm nay: 2 sale + 1 sale 3 ngày trước + 1 return trừ doanh thu.
-- Schema hiện tại bán hàng thu tiền ngay, không còn paid_amount/payment_status trên hóa đơn.
INSERT INTO invoices (code, customer_id, warehouse_id, type, subtotal, discount_amount, tax_amount,
                      total_amount, payment_method, status, created_at, created_by)
SELECT 'DASH-INV-001', c.id, w.id, 'SALE', 1000000, 0, 0, 1000000, 'CASH', 'COMPLETED', now(), u.id
FROM (SELECT id FROM customers WHERE code = 'KH-00002') c
CROSS JOIN (SELECT id FROM warehouses WHERE is_default = true LIMIT 1) w
CROSS JOIN (SELECT id FROM users WHERE username = 'admin' LIMIT 1) u
WHERE NOT EXISTS (SELECT 1 FROM invoices WHERE code = 'DASH-INV-001');

INSERT INTO invoices (code, customer_id, warehouse_id, type, subtotal, discount_amount, tax_amount,
                      total_amount, payment_method, status, created_at, created_by)
SELECT 'DASH-INV-002', c.id, w.id, 'SALE', 500000, 0, 0, 500000, 'TRANSFER', 'COMPLETED', now(), u.id
FROM (SELECT id FROM customers WHERE code = 'KH-00003') c
CROSS JOIN (SELECT id FROM warehouses WHERE is_default = true LIMIT 1) w
CROSS JOIN (SELECT id FROM users WHERE username = 'admin' LIMIT 1) u
WHERE NOT EXISTS (SELECT 1 FROM invoices WHERE code = 'DASH-INV-002');

INSERT INTO invoices (code, customer_id, warehouse_id, type, subtotal, discount_amount, tax_amount,
                      total_amount, payment_method, status, created_at, created_by)
SELECT 'DASH-INV-003', c.id, w.id, 'SALE', 300000, 0, 0, 300000, NULL, 'COMPLETED',
       now() - INTERVAL '3 days', u.id
FROM (SELECT id FROM customers WHERE code = 'KH-00002') c
CROSS JOIN (SELECT id FROM warehouses WHERE is_default = true LIMIT 1) w
CROSS JOIN (SELECT id FROM users WHERE username = 'admin' LIMIT 1) u
WHERE NOT EXISTS (SELECT 1 FROM invoices WHERE code = 'DASH-INV-003');

INSERT INTO invoices (code, customer_id, warehouse_id, type, subtotal, discount_amount, tax_amount,
                      total_amount, payment_method, status, created_at, created_by)
SELECT 'DASH-RET-001', c.id, w.id, 'RETURN', 100000, 0, 0, 100000, NULL, 'COMPLETED', now(), u.id
FROM (SELECT id FROM customers WHERE code = 'KH-00002') c
CROSS JOIN (SELECT id FROM warehouses WHERE is_default = true LIMIT 1) w
CROSS JOIN (SELECT id FROM users WHERE username = 'admin' LIMIT 1) u
WHERE NOT EXISTS (SELECT 1 FROM invoices WHERE code = 'DASH-RET-001');

-- Chi tiết hóa đơn (variant TEST-WATER-500, giá vốn 6000 để tính COGS)
INSERT INTO invoice_items (invoice_id, variant_id, quantity, unit_price, discount_rate, discount_amount,
                           tax_category_id, tax_amount, line_total)
SELECT i.id, v.id, q.qty, 100000, 0, 0, t.id, 0, q.qty * 100000
FROM (VALUES ('DASH-INV-001', 10), ('DASH-INV-002', 5), ('DASH-INV-003', 3), ('DASH-RET-001', 1)) AS q(code, qty)
JOIN invoices i ON i.code = q.code
JOIN product_variants v ON v.sku = 'TEST-WATER-500'
CROSS JOIN (SELECT id FROM tax_categories WHERE name = 'VAT 10%' LIMIT 1) t
WHERE NOT EXISTS (SELECT 1 FROM invoice_items ii WHERE ii.invoice_id = i.id);

-- Xuất kho tương ứng 2 hóa đơn bán hôm nay (RETURN không xuất, hàng trả lại nhập kho sau)
INSERT INTO stock_movements (variant_id, warehouse_id, type, quantity, reference_type, reference_id, note, created_by)
SELECT v.id, w.id, 'OUT', -q.qty, 'INVOICE', i.id, 'Seed test UC20 dashboard', u.id
FROM (VALUES ('DASH-INV-001', 10), ('DASH-INV-002', 5)) AS q(code, qty)
JOIN invoices i ON i.code = q.code
JOIN product_variants v ON v.sku = 'TEST-WATER-500'
CROSS JOIN (SELECT id FROM warehouses WHERE is_default = true LIMIT 1) w
CROSS JOIN (SELECT id FROM users WHERE username = 'admin' LIMIT 1) u
WHERE NOT EXISTS (SELECT 1 FROM stock_movements sm WHERE sm.reference_type = 'INVOICE' AND sm.reference_id = i.id);

-- 6. Phiếu nhập quá hạn (due hôm qua, còn nợ 2M) để test payableOverdue
INSERT INTO purchase_orders (supplier_id, warehouse_id, code, date, due_date, paid_amount, payment_status,
                             status, subtotal, tax_amount, total_amount, created_by)
SELECT s.id, w.id, 'DASH-PO-001', CURRENT_DATE, CURRENT_DATE - 1, 1000000, 'PARTIAL',
       'COMPLETED', 3000000, 0, 3000000, u.id
FROM (SELECT id FROM suppliers WHERE code = 'NCC-00001') s
CROSS JOIN (SELECT id FROM warehouses WHERE is_default = true LIMIT 1) w
CROSS JOIN (SELECT id FROM users WHERE username = 'admin' LIMIT 1) u
WHERE NOT EXISTS (SELECT 1 FROM purchase_orders WHERE code = 'DASH-PO-001');

INSERT INTO purchase_order_items (purchase_order_id, variant_id, quantity, unit_cost, tax_category_id, tax_amount, line_total)
SELECT po.id, v.id, 500, 6000, t.id, 0, 3000000
FROM purchase_orders po
JOIN product_variants v ON v.sku = 'TEST-WATER-500'
CROSS JOIN (SELECT id FROM tax_categories WHERE name = 'VAT 10%' LIMIT 1) t
WHERE po.code = 'DASH-PO-001'
  AND NOT EXISTS (SELECT 1 FROM purchase_order_items poi WHERE poi.purchase_order_id = po.id);

INSERT INTO stock_movements (variant_id, warehouse_id, type, quantity, reference_type, reference_id, note, created_by)
SELECT v.id, w.id, 'IN', 500, 'PURCHASE_ORDER', po.id, 'Seed test UC20 dashboard', u.id
FROM purchase_orders po
JOIN product_variants v ON v.sku = 'TEST-WATER-500'
CROSS JOIN (SELECT id FROM warehouses WHERE is_default = true LIMIT 1) w
CROSS JOIN (SELECT id FROM users WHERE username = 'admin' LIMIT 1) u
WHERE po.code = 'DASH-PO-001'
  AND NOT EXISTS (SELECT 1 FROM stock_movements sm WHERE sm.reference_type = 'PURCHASE_ORDER' AND sm.reference_id = po.id);
