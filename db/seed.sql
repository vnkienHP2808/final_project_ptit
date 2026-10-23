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

-- Hồ sơ công ty mặc định (id = 1): ADMIN sửa lại tên/mã số thuế + TK nhận QR ở màn hình cài đặt
INSERT INTO company_info (id, name, tax_code, bank_bin, bank_account_no, bank_account_name)
    OVERRIDING SYSTEM VALUE
VALUES (1, 'SmallBiz', '0000000000', NULL, NULL, NULL)
ON CONFLICT (id) DO NOTHING;

-- =====================================================================
-- SEED PHỤC VỤ TEST API KHÁCH HÀNG (dev only)
-- Khách: 1 lẻ chưa mua gì (xóa được), 1 sỉ đang nợ, 1 sỉ đã trả hết.
-- =====================================================================

INSERT INTO tax_categories (name, rate, effective_from, description)
VALUES ('VAT 10%', 10, '2024-01-01', 'Thuế suất phổ thông cho hàng hóa')
ON CONFLICT (name, effective_from) DO NOTHING;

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

INSERT INTO product_variants (product_id, sku, variant_name, cost_price, sale_price, minimum_stock)
VALUES (
    (SELECT id FROM products WHERE name = 'Nuoc suoi' LIMIT 1),
    'TEST-WATER-500', 'Chai 500ml', 6000, 100000, 10)
ON CONFLICT (sku) DO NOTHING;

-- KH-00001: khách lẻ, chưa mua gì -> test xóa thành công
-- KH-00002: khách sỉ, đã mua hàng (trả đủ, không công nợ)
-- KH-00003: khách sỉ, đã mua hàng -> test xóa mềm dù có lịch sử
INSERT INTO customers (code, name, phone, email, customer_group)
VALUES
    ('KH-00001', 'Nguyen Van An', '0900000001', 'an@smallbiz.local', 'RETAIL'),
    ('KH-00002', 'Tran Thi Bich', '0900000002', 'bich@smallbiz.local', 'WHOLESALE'),
    ('KH-00003', 'Le Van Cuong', '0900000003', 'cuong@smallbiz.local', 'WHOLESALE')
ON CONFLICT (code) DO NOTHING;

-- HD-TEST-01: KH-00002 (trả đủ, không công nợ)
INSERT INTO invoices (code, customer_id, warehouse_id, subtotal, tax_amount, total_amount, status, created_by)
VALUES ('HD-TEST-01',
    (SELECT id FROM customers WHERE code = 'KH-00002'),
    (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
    10000000, 1000000, 11000000, 'COMPLETED',
    (SELECT id FROM users WHERE username = 'admin'))
ON CONFLICT (code) DO NOTHING;

INSERT INTO invoice_items (invoice_id, variant_id, quantity, unit_price, tax_category_id, tax_rate, tax_amount, line_total)
SELECT
    (SELECT id FROM invoices WHERE code = 'HD-TEST-01'),
    (SELECT id FROM product_variants WHERE sku = 'TEST-WATER-500'),
    100, 100000,
    (SELECT id FROM tax_categories WHERE name = 'VAT 10%' ORDER BY effective_from DESC LIMIT 1),
    10, 1000000, 11000000
WHERE NOT EXISTS (SELECT 1 FROM invoices WHERE code = 'HD-TEST-01' AND id IN (SELECT invoice_id FROM invoice_items));

-- HD-TEST-02: KH-00002 (trả đủ, không công nợ)
INSERT INTO invoices (code, customer_id, warehouse_id, subtotal, tax_amount, total_amount, status, created_by)
VALUES ('HD-TEST-02',
    (SELECT id FROM customers WHERE code = 'KH-00002'),
    (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
    5000000, 500000, 5500000, 'COMPLETED',
    (SELECT id FROM users WHERE username = 'admin'))
ON CONFLICT (code) DO NOTHING;

INSERT INTO invoice_items (invoice_id, variant_id, quantity, unit_price, tax_category_id, tax_rate, tax_amount, line_total)
SELECT
    (SELECT id FROM invoices WHERE code = 'HD-TEST-02'),
    (SELECT id FROM product_variants WHERE sku = 'TEST-WATER-500'),
    50, 100000,
    (SELECT id FROM tax_categories WHERE name = 'VAT 10%' ORDER BY effective_from DESC LIMIT 1),
    10, 500000, 5500000
WHERE NOT EXISTS (SELECT 1 FROM invoices WHERE code = 'HD-TEST-02' AND id IN (SELECT invoice_id FROM invoice_items));

-- HD-TEST-03: KH-00003 (trả đủ, xóa mềm vẫn được)
INSERT INTO invoices (code, customer_id, warehouse_id, subtotal, tax_amount, total_amount, status, created_by)
VALUES ('HD-TEST-03',
    (SELECT id FROM customers WHERE code = 'KH-00003'),
    (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
    2000000, 200000, 2200000, 'COMPLETED',
    (SELECT id FROM users WHERE username = 'admin'))
ON CONFLICT (code) DO NOTHING;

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
