-- Seed test UC20 Dashboard (dev only). Mọi mã đều prefix DASH- để dễ dọn.
-- Chạy sau db/seed.sql:
--   docker exec -i smallbiz-postgres psql -U postgres -d smallbiz_manager < db/seed-dashboard-uc20.sql
-- Chạy lại an toàn (mọi INSERT đều có guard).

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
     13500000, 12000000, 1260000, 1240000,
     0, 0, 12240000, 'APPROVED'),
    ((SELECT id FROM employees WHERE code = 'NV-DASH-02'), '2026-10', 8000000, 26, 26,
     8000000, 0, 0, 500000, 0,
     8500000, 8000000, 840000, 0,
     0, 0, 7660000, 'APPROVED')
ON CONFLICT DO NOTHING;

-- 3. Biến thể sắp hết (tồn 5 < min 20) để test widget low-stock
INSERT INTO product_variants (product_id, sku, variant_name, cost_price, sale_price, minimum_stock)
SELECT p.id, 'DASH-TEA-350', 'Tra sua 350ml', 8000, 15000, 20
FROM products p WHERE p.name = 'Nuoc suoi' LIMIT 1
ON CONFLICT (sku) DO NOTHING;

-- 4. Nhập kho seed (bù tồn âm do test UC khác để lại + hàng cho biến thể mới)
INSERT INTO stock_movements (variant_id, warehouse_id, type, quantity, reference_type, note, created_by)
SELECT v.id, w.id, 'IN', q.qty, 'SEED', 'Seed test UC20 dashboard', u.id
FROM (VALUES ('TEST-WATER-500', 2000), ('DASH-TEA-350', 5)) AS q(sku, qty)
JOIN product_variants v ON v.sku = q.sku
CROSS JOIN (SELECT id FROM warehouses WHERE name = 'Kho trung tam' LIMIT 1) w
CROSS JOIN (SELECT id FROM users WHERE username = 'admin' LIMIT 1) u
WHERE NOT EXISTS (
    SELECT 1 FROM stock_movements sm
    WHERE sm.variant_id = v.id AND sm.reference_type = 'SEED' AND sm.note = 'Seed test UC20 dashboard'
);

-- 5. Hóa đơn bán hôm nay: 2 sale + 1 sale 3 ngày trước + 1 return trừ doanh thu.
-- Schema hiện tại bán hàng thu tiền ngay, không còn paid_amount/payment_status trên hóa đơn.
INSERT INTO invoices (code, customer_id, warehouse_id, type, subtotal, discount_amount, tax_amount,
                      total_amount, payment_method, status, created_at, created_by)
SELECT 'DASH-INV-001', 2, 1, 'SALE', 1000000, 0, 0, 1000000, 'CASH', 'COMPLETED', now(), 2
WHERE NOT EXISTS (SELECT 1 FROM invoices WHERE code = 'DASH-INV-001');

INSERT INTO invoices (code, customer_id, warehouse_id, type, subtotal, discount_amount, tax_amount,
                      total_amount, payment_method, status, created_at, created_by)
SELECT 'DASH-INV-002', 3, 1, 'SALE', 500000, 0, 0, 500000, 'TRANSFER', 'COMPLETED', now(), 2
WHERE NOT EXISTS (SELECT 1 FROM invoices WHERE code = 'DASH-INV-002');

INSERT INTO invoices (code, customer_id, warehouse_id, type, subtotal, discount_amount, tax_amount,
                      total_amount, payment_method, status, created_at, created_by)
SELECT 'DASH-INV-003', 2, 1, 'SALE', 300000, 0, 0, 300000, NULL, 'COMPLETED', now() - INTERVAL '3 days', 2
WHERE NOT EXISTS (SELECT 1 FROM invoices WHERE code = 'DASH-INV-003');

INSERT INTO invoices (code, customer_id, warehouse_id, type, subtotal, discount_amount, tax_amount,
                      total_amount, payment_method, status, created_at, created_by)
SELECT 'DASH-RET-001', 2, 1, 'RETURN', 100000, 0, 0, 100000, NULL, 'COMPLETED', now(), 2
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
SELECT v.id, 1, 'OUT', -q.qty, 'INVOICE', i.id, 'Seed test UC20 dashboard', 2
FROM (VALUES ('DASH-INV-001', 10), ('DASH-INV-002', 5)) AS q(code, qty)
JOIN invoices i ON i.code = q.code
JOIN product_variants v ON v.sku = 'TEST-WATER-500'
WHERE NOT EXISTS (SELECT 1 FROM stock_movements sm WHERE sm.reference_type = 'INVOICE' AND sm.reference_id = i.id);

-- 6. Phiếu nhập quá hạn (due hôm qua, còn nợ 2M) để test payableOverdue
INSERT INTO purchase_orders (supplier_id, warehouse_id, code, date, due_date, paid_amount, payment_status,
                             status, subtotal, tax_amount, total_amount, created_by)
SELECT 1, 1, 'DASH-PO-001', CURRENT_DATE, CURRENT_DATE - 1, 1000000, 'PARTIAL',
       'COMPLETED', 3000000, 0, 3000000, 2
WHERE NOT EXISTS (SELECT 1 FROM purchase_orders WHERE code = 'DASH-PO-001');

INSERT INTO purchase_order_items (purchase_order_id, variant_id, quantity, unit_cost, tax_category_id, tax_amount, line_total)
SELECT po.id, v.id, 500, 6000, t.id, 0, 3000000
FROM purchase_orders po
JOIN product_variants v ON v.sku = 'TEST-WATER-500'
CROSS JOIN (SELECT id FROM tax_categories WHERE name = 'VAT 10%' LIMIT 1) t
WHERE po.code = 'DASH-PO-001'
  AND NOT EXISTS (SELECT 1 FROM purchase_order_items poi WHERE poi.purchase_order_id = po.id);

INSERT INTO stock_movements (variant_id, warehouse_id, type, quantity, reference_type, reference_id, note, created_by)
SELECT v.id, 1, 'IN', 500, 'PURCHASE_ORDER', po.id, 'Seed test UC20 dashboard', 2
FROM purchase_orders po
JOIN product_variants v ON v.sku = 'TEST-WATER-500'
WHERE po.code = 'DASH-PO-001'
  AND NOT EXISTS (SELECT 1 FROM stock_movements sm WHERE sm.reference_type = 'PURCHASE_ORDER' AND sm.reference_id = po.id);
