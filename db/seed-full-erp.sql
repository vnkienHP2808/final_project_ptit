-- Full, additive ERP demo fixtures. Requires init.sql + migrations/002_ai_inputs.sql.
-- Run seed.sql first for the original application accounts and salary rules.
-- Synthetic data only; tax classifications are demo inputs, not legal guidance.
-- Existing business records, credentials and configured salary rules are preserved.
BEGIN;
SELECT pg_advisory_xact_lock(20261115, 1);
SET LOCAL TIME ZONE 'Asia/Ho_Chi_Minh';
SET LOCAL statement_timeout = '120s';

DO $$ BEGIN
    IF current_database() = 'ai' THEN RAISE EXCEPTION 'This seed is for ERP only'; END IF;
    IF NOT EXISTS (SELECT 1 FROM company_info WHERE id = 1) THEN
        RAISE EXCEPTION 'Run db/seed.sql first';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema() AND table_name = 'tax_categories' AND column_name = 'code') THEN
        RAISE EXCEPTION 'Run db/migrations/002_ai_inputs.sql first';
    END IF;
    IF CURRENT_DATE <= DATE '2026-08-01' THEN RAISE EXCEPTION 'Demo history starts 2026-08-01'; END IF;
END $$;

CREATE TEMP TABLE demo_config ON COMMIT DROP AS
-- Keep the initial snapshot date on subsequent runs, including runs on later days.
SELECT DATE '2026-08-01' AS start_date,
 coalesce((SELECT stocktake_date FROM stocktakes WHERE code='DM-KK-APPROVED'),CURRENT_DATE-1) AS end_date;

-- 1. Reference data and six dedicated demo accounts (password: 123456).
INSERT INTO customer_group_policies(customer_group, default_discount_rate, max_discount_rate)
VALUES ('RETAIL',0,10), ('WHOLESALE',10,30), ('VIP',15,50)
ON CONFLICT(customer_group) DO NOTHING;

INSERT INTO roles(name,code,description) VALUES
('Chủ doanh nghiệp','OWNER','Chủ doanh nghiệp'),('Quản trị viên','ADMIN','Quản trị'),
('Bán hàng','SALES_STAFF','Bán hàng'),('Thủ kho','WAREHOUSE_STAFF','Quản lý kho'),
('Kế toán','ACCOUNTANT','Kế toán'),('Nhân sự','HR_STAFF','Nhân sự')
ON CONFLICT(code) DO NOTHING;

CREATE TEMP TABLE demo_accounts(n,username,full_name,role_code) ON COMMIT DROP AS VALUES
(1,'demo_owner','Nguyễn Minh Anh','OWNER'),(2,'demo_admin','Trần Hoàng Nam','ADMIN'),
(3,'demo_sales','Lê Thu Hà','SALES_STAFF'),(4,'demo_warehouse','Phạm Đức Huy','WAREHOUSE_STAFF'),
(5,'demo_accountant','Hoàng Ngọc Lan','ACCOUNTANT'),(6,'demo_hr','Vũ Thanh Tâm','HR_STAFF'),
(7,'demo_tax_reviewer','Đặng Thu Trang','TAX_REVIEWER');
INSERT INTO users(full_name,username,password,email,status)
SELECT full_name,username,'$2a$10$hfUgYjAOjNv3pZBoUie6qeWLgYz7TctrS1FTgmk3pFaar6Jfs9AyW',
       username || '@erp-demo.example','ACTIVE'::user_status FROM demo_accounts
ON CONFLICT(username) DO NOTHING;
INSERT INTO user_roles(user_id,role_id)
SELECT u.id,r.id FROM demo_accounts a JOIN users u USING(username) JOIN roles r ON r.code=a.role_code
ON CONFLICT(user_id,role_id) DO NOTHING;

-- Fill only unconfigured company context; retain company identity and banking details.
UPDATE company_info SET
 business_type=CASE WHEN business_type='UNKNOWN' THEN 'COMPANY' ELSE business_type END,
 vat_method=CASE WHEN vat_method='UNKNOWN' THEN 'DEDUCTION' ELSE vat_method END,
 main_industry=COALESCE(main_industry,'Bán lẻ hàng tiêu dùng - dữ liệu demo')
WHERE id=1 AND (business_type='UNKNOWN' OR vat_method='UNKNOWN' OR main_industry IS NULL);

INSERT INTO tax_categories(name,rate,effective_from,code,tax_type,treatment,description)
VALUES
('DEMO VAT 0%',0,'2026-01-01','DEMO_VAT0','VAT','ZERO_RATED','Synthetic demo classification; review before real use'),
('DEMO VAT 5%',5,'2026-01-01','DEMO_VAT5','VAT','TAXABLE','Synthetic demo classification; review before real use'),
('DEMO VAT 8%',8,'2026-01-01','DEMO_VAT8','VAT','TAXABLE','Synthetic demo classification; review before real use'),
('DEMO VAT 10%',10,'2026-01-01','DEMO_VAT10','VAT','TAXABLE','Synthetic demo classification; review before real use')
ON CONFLICT DO NOTHING;

CREATE TEMP TABLE demo_warehouses ON COMMIT DROP AS
SELECT n, CASE WHEN n=1 THEN coalesce((SELECT name FROM warehouses WHERE is_default), 'DEMO - '||name)
 ELSE 'DEMO - '||name END AS name FROM (VALUES
(1,'Kho trung tâm'),(2,'Cửa hàng Quận 1'),(3,'Cửa hàng Thủ Đức')) x(n,name);
INSERT INTO warehouses(name,address,is_default)
SELECT name,CASE n WHEN 1 THEN 'Quận 7, TP.HCM' WHEN 2 THEN 'Quận 1, TP.HCM' ELSE 'Thủ Đức, TP.HCM' END,
 n=1 AND NOT EXISTS(SELECT 1 FROM warehouses WHERE is_default)
FROM demo_warehouses ON CONFLICT(name) DO NOTHING;
ALTER TABLE demo_warehouses ADD COLUMN id BIGINT;
UPDATE demo_warehouses d SET id=w.id FROM warehouses w WHERE w.name=d.name;

CREATE TEMP TABLE demo_suppliers ON COMMIT DROP AS
SELECT n,'DM-NCC' || lpad(n::text,2,'0') AS code,name FROM (VALUES
(1,'Phân phối đồ uống Minh Phát'),(2,'Thực phẩm An Nhiên'),(3,'Sữa và dinh dưỡng Việt'),
(4,'Gia dụng Hòa Bình'),(5,'Chăm sóc cá nhân Ánh Dương'),(6,'Văn phòng phẩm Thành Công'),
(7,'Nông sản Bình Minh'),(8,'Đối tác ngừng giao dịch')) x(n,name);
INSERT INTO suppliers(code,name,address,phone,email,contact_person,payment_term,opening_balance,status,lead_time_days)
SELECT code,name || ' (demo)','TP.HCM','0289900' || lpad(n::text,4,'0'),
 lower(code)||'@erp-demo.example','Người phụ trách demo '||n,
 CASE n%3 WHEN 0 THEN 'COD' WHEN 1 THEN 'NET_30' ELSE 'NET_60' END,
 CASE WHEN n IN (1,2) THEN 5000000 ELSE 0 END,
 CASE WHEN n=8 THEN 'INACTIVE' ELSE 'ACTIVE' END,2+n FROM demo_suppliers
ON CONFLICT(code) DO NOTHING;
ALTER TABLE demo_suppliers ADD COLUMN id BIGINT;
UPDATE demo_suppliers d SET id=s.id FROM suppliers s WHERE s.code=d.code;

CREATE TEMP TABLE demo_customers ON COMMIT DROP AS
SELECT n,'DM-KH'||lpad(n::text,3,'0') AS code,
 (ARRAY['Nguyễn','Trần','Lê','Phạm','Hoàng','Vũ','Đặng','Đỗ'])[(n-1)%8+1] || ' ' ||
 (ARRAY['Minh Anh','Thu Hà','Hoàng Nam','Ngọc Lan','Đức Huy','Thanh Tâm','Gia Bảo','Quỳnh Mai'])[((n-1)/8)%8+1] AS name
FROM generate_series(1,60) n;
INSERT INTO customers(code,name,phone,email,address,customer_group_policy_id,point,note)
SELECT d.code,d.name,'089900'||lpad(n::text,4,'0'),lower(code)||'@erp-demo.example',
 'Địa chỉ demo '||n||', TP.HCM',p.id,0,'Dữ liệu demo ERP tổng hợp'
FROM demo_customers d JOIN customer_group_policies p
 ON p.customer_group=CASE WHEN n%10=0 THEN 'VIP' WHEN n%3=0 THEN 'WHOLESALE' ELSE 'RETAIL' END
ON CONFLICT(code) DO NOTHING;
ALTER TABLE demo_customers ADD COLUMN id BIGINT;
UPDATE demo_customers d SET id=c.id FROM customers c WHERE c.code=d.code;

-- 2. 100 recognizable products, two variants each, ten categories.
CREATE TEMP TABLE demo_catalog ON COMMIT DROP AS
SELECT row_number() OVER(ORDER BY c.n,p.ord)::int AS n,c.category,c.unit,c.tax_code,
       p.name,c.base_cost+(p.ord-1)*1000 AS cost
FROM (VALUES
 (1,'Đồ uống','chai','DEMO_VAT8',6000,ARRAY['Nước suối La Vie','Nước suối Aquafina','Trà xanh Không Độ','Trà Ô Long Tea Plus','Nước cam Twister','Nước ngọt Coca Cola','Nước ngọt Pepsi','Nước tăng lực Sting','Nước dừa Cocoxim','Trà bí đao Wonderfarm']),
 (2,'Sữa và dinh dưỡng','hộp','DEMO_VAT8',18000,ARRAY['Sữa tươi Vinamilk','Sữa tươi TH True Milk','Sữa tươi Dutch Lady','Sữa đậu nành Fami','Sữa chua Vinamilk','Sữa đặc Ông Thọ','Sữa yến mạch Oatside','Sữa hạt 137 Degrees','Sữa ca cao Milo','Sữa chua uống Yakult']),
 (3,'Thực phẩm khô','gói','DEMO_VAT8',10000,ARRAY['Mì Hảo Hảo','Mì Omachi','Mì Cung Đình','Miến Phú Hương','Phở Vifon','Bún khô Safoco','Nui Meizan','Cháo ăn liền Gấu Đỏ','Yến mạch Quaker','Ngũ cốc Nestle']),
 (4,'Gạo và nông sản','túi','DEMO_VAT5',25000,ARRAY['Gạo ST25','Gạo Jasmine','Gạo Bắc Hương','Gạo lứt đỏ','Gạo nếp cái hoa vàng','Đậu xanh bóc vỏ','Đậu đỏ nguyên hạt','Đậu đen xanh lòng','Hạt sen khô','Mè trắng']),
 (5,'Gia vị và dầu ăn','chai','DEMO_VAT8',22000,ARRAY['Dầu ăn Neptune','Dầu ăn Simply','Nước mắm Nam Ngư','Nước mắm Chin Su','Nước tương Maggi','Tương ớt Cholimex','Hạt nêm Knorr','Bột ngọt Ajinomoto','Đường Biên Hòa','Muối i ốt Bạc Liêu']),
 (6,'Bánh kẹo','gói','DEMO_VAT8',15000,ARRAY['Bánh Oreo','Bánh Chocopie','Bánh Cosy','Bánh AFC','Kẹo Alpenliebe','Kẹo Mentos','Kẹo dẻo Haribo','Snack Oishi','Khoai tây Lay s','Bánh gạo One One']),
 (7,'Chăm sóc cá nhân','chai','DEMO_VAT8',35000,ARRAY['Dầu gội Clear','Dầu gội Sunsilk','Sữa tắm Lifebuoy','Sữa tắm Dove','Kem đánh răng PS','Kem đánh răng Colgate','Bàn chải Oral B','Nước súc miệng Listerine','Sữa rửa mặt Simple','Khăn ướt Bobby']),
 (8,'Hóa phẩm gia đình','túi','DEMO_VAT8',28000,ARRAY['Nước giặt Omo','Nước giặt Ariel','Bột giặt Tide','Nước xả Comfort','Nước xả Downy','Nước rửa chén Sunlight','Nước lau sàn Gift','Nước tẩy Vim','Túi rác tự hủy','Khăn giấy Pulppy']),
 (9,'Gia dụng','cái','DEMO_VAT10',40000,ARRAY['Bình giữ nhiệt inox','Hộp cơm Lock Lock','Chảo chống dính Sunhouse','Nồi inox Elmich','Ly thủy tinh Ocean','Bộ chén sứ Minh Long','Rổ nhựa Duy Tân','Thớt nhựa kháng khuẩn','Dao bếp inox','Móc áo nhựa']),
 (10,'Văn phòng phẩm','hộp','DEMO_VAT10',12000,ARRAY['Bút bi Thiên Long','Bút gel Thiên Long','Bút chì Staedtler','Vở Campus','Sổ tay Hồng Hà','Giấy in Double A','Băng keo trong','Bìa hồ sơ A4','Kéo văn phòng','Bút nhớ dòng Stabilo'])
) c(n,category,unit,tax_code,base_cost,names)
CROSS JOIN LATERAL unnest(c.names) WITH ORDINALITY p(name,ord);
INSERT INTO categories(name,max_discount_rate)
SELECT DISTINCT category,20 FROM demo_catalog ON CONFLICT(name) DO NOTHING;
INSERT INTO products(name,description,category_id,unit,tax_category_id,max_discount_rate)
SELECT d.name,'DEMO-ERP: '||d.name||'; sản phẩm mô phỏng phục vụ kiểm thử ERP.',c.id,d.unit,t.id,20
FROM demo_catalog d JOIN categories c ON c.name=d.category JOIN tax_categories t ON t.code=d.tax_code
WHERE NOT EXISTS (SELECT 1 FROM products p WHERE p.description LIKE 'DEMO-ERP:%' AND p.name=d.name);
CREATE TEMP TABLE demo_variants ON COMMIT DROP AS
SELECT d.n AS product_n,(d.n-1)*2+s.n AS n,'DM-SKU-'||lpad(d.n::text,3,'0')||'-'||s.n AS sku,
 p.id AS product_id,d.cost*s.n AS cost,round(d.cost*s.n*1.35/500)*500 AS price,
 CASE WHEN s.n=1 THEN 'Quy cách tiêu chuẩn' ELSE 'Quy cách lớn' END AS variant_name,
 ((d.n-1)%7)+1 AS supplier_n
FROM demo_catalog d JOIN products p ON p.name=d.name AND p.description LIKE 'DEMO-ERP:%'
CROSS JOIN generate_series(1,2) s(n);
INSERT INTO product_variants(product_id,sku,barcode,variant_name,attributes,cost_price,sale_price,minimum_stock)
SELECT product_id,sku,'299' || lpad(n::text,10,'0'),variant_name,
 jsonb_build_object('demo',true,'pack',CASE WHEN n%2=1 THEN 'standard' ELSE 'large' END),cost,price,10+n%15
FROM demo_variants ON CONFLICT(sku) DO NOTHING;
ALTER TABLE demo_variants ADD COLUMN id BIGINT;
UPDATE demo_variants d SET id=v.id FROM product_variants v WHERE v.sku=d.sku;

-- 3. Purchase orders, line totals and debt allocations.
CREATE TEMP TABLE demo_po_source ON COMMIT DROP AS
SELECT 'DM-PN-'||to_char(d,'YYYYMMDD')||'-'||w.n||'-'||s.n AS code,d::date AS date,
 w.id AS warehouse_id,s.id AS supplier_id,s.n AS supplier_n,
 CASE WHEN d::date=(SELECT end_date FROM demo_config) AND s.n=7 THEN 'DRAFT'
      WHEN s.n=6 AND extract(day FROM d)::int%3=0 THEN 'CANCELLED' ELSE 'COMPLETED' END AS status,
 (extract(day FROM d)::int+s.n+w.n)%3 AS paid_kind
FROM demo_config cfg CROSS JOIN LATERAL generate_series(cfg.start_date,cfg.end_date,INTERVAL '7 day') d
CROSS JOIN demo_warehouses w CROSS JOIN demo_suppliers s WHERE s.n<=7;
-- Extra drafts are always available for editing in the UI.
INSERT INTO demo_po_source
SELECT 'DM-PN-DRAFT-'||w.n,cfg.end_date,w.id,s.id,s.n,'DRAFT',0
FROM demo_config cfg CROSS JOIN demo_warehouses w JOIN demo_suppliers s ON s.n=w.n;
CREATE TEMP TABLE demo_new_po ON COMMIT DROP AS
WITH added AS (
 INSERT INTO purchase_orders(code,supplier_id,warehouse_id,supplier_invoice_no,note,date,due_date,status,created_by,created_at)
 SELECT code,supplier_id,warehouse_id,'DEMO-'||code,'Nhập hàng demo ERP',date,date+30,status,
 (SELECT id FROM users WHERE username='demo_warehouse'),date+TIME '07:00'
 FROM demo_po_source ON CONFLICT(code) DO NOTHING RETURNING id,code
) SELECT * FROM added;
INSERT INTO purchase_order_items(purchase_order_id,variant_id,quantity,unit_cost,tax_category_id,tax_rate,tax_amount,line_total)
SELECT a.id,v.id,qty.q,v.cost_price,p.tax_category_id,t.rate,
 round(qty.q*v.cost_price*t.rate/100,2),qty.q*v.cost_price+round(qty.q*v.cost_price*t.rate/100,2)
FROM demo_new_po a JOIN demo_po_source src USING(code)
JOIN demo_variants dv ON dv.supplier_n=src.supplier_n JOIN product_variants v ON v.id=dv.id
JOIN products p ON p.id=v.product_id JOIN tax_categories t ON t.id=p.tax_category_id
CROSS JOIN LATERAL (SELECT (15+dv.n%11)::numeric AS q) qty;
UPDATE purchase_orders po SET subtotal=x.subtotal,tax_amount=x.tax,total_amount=x.total,
 paid_amount=CASE src.paid_kind WHEN 0 THEN 0 WHEN 1 THEN round(x.total/2,2) ELSE x.total END,
 payment_status=CASE src.paid_kind WHEN 0 THEN 'UNPAID' WHEN 1 THEN 'PARTIAL' ELSE 'PAID' END
FROM (SELECT i.purchase_order_id,sum(i.quantity*i.unit_cost) subtotal,sum(i.tax_amount) tax,sum(i.line_total) total
      FROM purchase_order_items i JOIN demo_new_po n ON n.id=i.purchase_order_id GROUP BY i.purchase_order_id) x,
 demo_po_source src WHERE po.id=x.purchase_order_id AND src.code=po.code;
UPDATE purchase_orders po SET paid_amount=0,payment_status='UNPAID'
FROM demo_new_po n WHERE po.id=n.id AND po.status<>'COMPLETED';
INSERT INTO supplier_payments(code,supplier_id,amount,payment_method,payment_date,note,kind,created_by,created_at)
SELECT replace(po.code,'DM-PN-','DM-PC-'),po.supplier_id,po.paid_amount,'TRANSFER',po.date+1,
 'Thanh toán phiếu nhập demo','ORDER',(SELECT id FROM users WHERE username='demo_accountant'),po.date+1+TIME '09:00'
FROM purchase_orders po JOIN demo_po_source src USING(code) WHERE po.paid_amount>0
ON CONFLICT(code) DO NOTHING;
INSERT INTO supplier_payment_allocations(payment_id,purchase_order_id,amount)
SELECT sp.id,po.id,sp.amount FROM purchase_orders po JOIN demo_po_source src USING(code)
JOIN supplier_payments sp ON sp.code=replace(po.code,'DM-PN-','DM-PC-')
WHERE NOT EXISTS (SELECT 1 FROM supplier_payment_allocations a WHERE a.payment_id=sp.id AND a.purchase_order_id=po.id);
INSERT INTO supplier_payments(code,supplier_id,amount,payment_method,payment_date,note,kind,created_by)
SELECT 'DM-PC-OPEN-'||s.n,s.id,2000000,'CASH',cfg.start_date,'Trả một phần dư nợ đầu kỳ demo','OPENING',
 (SELECT id FROM users WHERE username='demo_accountant')
FROM demo_suppliers s CROSS JOIN demo_config cfg WHERE s.n IN (1,2)
ON CONFLICT(code) DO NOTHING;

-- 4. Twelve sales a day, five lines per sale; returns refer to previously sold variants.
CREATE TEMP TABLE demo_invoice_source ON COMMIT DROP AS
SELECT 'DM-HD-'||to_char(d,'YYYYMMDD')||'-'||lpad(sale.n::text,2,'0') AS code,
 d::date AS date,sale.n AS day_n,(d::date-cfg.start_date)*12+sale.n AS seq,
 d::date+TIME '08:00'+sale.n*INTERVAL '40 minute' AS created_at,w.id AS warehouse_id,
 CASE WHEN sale.n%5=0 THEN NULL ELSE c.id END AS customer_id,
 CASE WHEN sale.n=12 AND extract(day FROM d)::int%9=0 THEN 'CANCELLED'
      WHEN d::date=cfg.end_date AND sale.n>=10 THEN 'DRAFT' ELSE 'COMPLETED' END AS status,
 CASE WHEN sale.n%3=0 THEN 'TRANSFER' ELSE 'CASH' END AS method,'SALE'::text AS type
FROM demo_config cfg CROSS JOIN LATERAL generate_series(cfg.start_date,cfg.end_date,INTERVAL '1 day') d
CROSS JOIN generate_series(1,12) sale(n) JOIN demo_warehouses w ON w.n=(sale.n-1)%3+1
JOIN demo_customers c ON c.n=((d::date-cfg.start_date)*12+sale.n-1)%55+1;
INSERT INTO demo_invoice_source
SELECT 'DM-TH-'||to_char(date,'YYYYMMDD'),date,day_n,seq,created_at+INTERVAL '5 minute',warehouse_id,
customer_id,'COMPLETED',method,'RETURN' FROM demo_invoice_source
WHERE day_n=1 AND extract(day FROM date)::int%4=0;
CREATE TEMP TABLE demo_new_invoices ON COMMIT DROP AS
WITH added AS (
 INSERT INTO invoices(code,customer_id,warehouse_id,type,payment_method,status,created_at,created_by)
 SELECT code,customer_id,warehouse_id,type,method,status,created_at,(SELECT id FROM users WHERE username='demo_sales')
 FROM demo_invoice_source ON CONFLICT(code) DO NOTHING RETURNING id,code
) SELECT * FROM added;
INSERT INTO invoice_items(invoice_id,variant_id,quantity,unit_price,discount_rate,discount_amount,tax_category_id,tax_rate,tax_amount,line_total)
SELECT a.id,v.id,q.qty,v.sale_price,disc.rate,round(q.qty*v.sale_price*disc.rate/100,2),p.tax_category_id,t.rate,
 round((q.qty*v.sale_price-round(q.qty*v.sale_price*disc.rate/100,2))*t.rate/100,2),
 q.qty*v.sale_price-round(q.qty*v.sale_price*disc.rate/100,2)+
 round((q.qty*v.sale_price-round(q.qty*v.sale_price*disc.rate/100,2))*t.rate/100,2)
FROM demo_new_invoices a JOIN demo_invoice_source src USING(code)
CROSS JOIN generate_series(1,5) line_n
JOIN demo_variants dv ON dv.n=((src.seq*7+line_n*31)%200)+1
JOIN product_variants v ON v.id=dv.id JOIN products p ON p.id=v.product_id
JOIN tax_categories t ON t.id=p.tax_category_id
CROSS JOIN LATERAL (SELECT CASE WHEN src.type='RETURN' THEN 1 ELSE 1+(src.seq+line_n)%4 END::numeric qty) q
CROSS JOIN LATERAL (SELECT CASE WHEN src.day_n%4=0 THEN 5 ELSE 0 END::numeric rate) disc
WHERE src.type='SALE' OR line_n=1;
UPDATE invoices inv SET subtotal=x.subtotal,discount_amount=x.discount,tax_amount=x.tax,total_amount=x.total
FROM (SELECT i.invoice_id,sum(i.quantity*i.unit_price) subtotal,sum(i.discount_amount) discount,
sum(i.tax_amount) tax,sum(i.line_total) total FROM invoice_items i JOIN demo_new_invoices n ON n.id=i.invoice_id
GROUP BY i.invoice_id) x WHERE inv.id=x.invoice_id;

-- 5. Signed stock ledger, opening balances, paired warehouse transfers and stocktakes.
INSERT INTO stock_movements(variant_id,warehouse_id,type,quantity,reference_type,reference_id,note,created_at,created_by)
SELECT v.id,w.id,'IN',60+v.n%20,'OPENING',NULL,'DEMO-ERP opening stock',cfg.start_date+TIME '06:00',
 (SELECT id FROM users WHERE username='demo_warehouse') FROM demo_variants v CROSS JOIN demo_warehouses w CROSS JOIN demo_config cfg
WHERE NOT EXISTS (SELECT 1 FROM stock_movements sm WHERE sm.variant_id=v.id AND sm.warehouse_id=w.id AND sm.reference_type='OPENING');
INSERT INTO stock_movements(variant_id,warehouse_id,type,quantity,reference_type,reference_id,note,created_at,created_by)
SELECT i.variant_id,po.warehouse_id,'IN',i.quantity,'PURCHASE_ORDER',po.id,'Nhập hàng demo ERP',po.created_at,po.created_by
FROM purchase_order_items i JOIN purchase_orders po ON po.id=i.purchase_order_id
WHERE po.code LIKE 'DM-PN-%' AND po.status='COMPLETED' AND NOT EXISTS
 (SELECT 1 FROM stock_movements sm WHERE sm.reference_type='PURCHASE_ORDER' AND sm.reference_id=po.id AND sm.variant_id=i.variant_id);
INSERT INTO stock_movements(variant_id,warehouse_id,type,quantity,reference_type,reference_id,note,created_at,created_by)
SELECT i.variant_id,inv.warehouse_id,CASE WHEN inv.type='RETURN' THEN 'RETURN' ELSE 'OUT' END,
 CASE WHEN inv.type='RETURN' THEN i.quantity ELSE -i.quantity END,'INVOICE',inv.id,'Bán/trả hàng demo ERP',inv.created_at,inv.created_by
FROM invoice_items i JOIN invoices inv ON inv.id=i.invoice_id
WHERE (inv.code LIKE 'DM-HD-%' OR inv.code LIKE 'DM-TH-%') AND inv.status='COMPLETED' AND NOT EXISTS
 (SELECT 1 FROM stock_movements sm WHERE sm.reference_type='INVOICE' AND sm.reference_id=inv.id AND sm.variant_id=i.variant_id);
INSERT INTO stock_transfers(variant_id,quantity,from_warehouse_id,to_warehouse_id,status,created_at,created_by)
SELECT v.id,5,w1.id,w2.id,CASE v.n%3 WHEN 0 THEN 'COMPLETED' WHEN 1 THEN 'PENDING' ELSE 'CANCELLED' END,
 cfg.start_date+INTERVAL '14 day 17 hour', (SELECT id FROM users WHERE username='demo_warehouse')
FROM demo_variants v CROSS JOIN demo_config cfg JOIN demo_warehouses w1 ON w1.n=1 JOIN demo_warehouses w2 ON w2.n=2
WHERE v.n<=18 AND NOT EXISTS (SELECT 1 FROM stock_transfers st WHERE st.variant_id=v.id AND st.from_warehouse_id=w1.id AND st.to_warehouse_id=w2.id);
INSERT INTO stock_movements(variant_id,warehouse_id,type,quantity,reference_type,reference_id,note,created_at,created_by)
SELECT st.variant_id,CASE WHEN leg.n=1 THEN st.from_warehouse_id ELSE st.to_warehouse_id END,
 CASE WHEN leg.n=1 THEN 'TRANSFER_OUT' ELSE 'TRANSFER_IN' END,
 CASE WHEN leg.n=1 THEN -st.quantity ELSE st.quantity END,'STOCK_TRANSFER',st.id,'Chuyển kho demo ERP',st.created_at,st.created_by
FROM stock_transfers st JOIN demo_variants v ON v.id=st.variant_id CROSS JOIN generate_series(1,2) leg(n)
WHERE st.status='COMPLETED' AND NOT EXISTS (SELECT 1 FROM stock_movements sm WHERE sm.reference_type='STOCK_TRANSFER'
AND sm.reference_id=st.id AND sm.type=CASE WHEN leg.n=1 THEN 'TRANSFER_OUT' ELSE 'TRANSFER_IN' END);

INSERT INTO stocktakes(code,warehouse_id,stocktake_date,status,note,reject_reason,created_by,approved_by,created_at,updated_at)
SELECT 'DM-KK-'||s.status,w.id,cfg.end_date,s.status,'Kiểm kê demo ERP',
 CASE WHEN s.status='REJECTED' THEN 'Cần kiểm đếm lại theo biên bản demo' END,
 (SELECT id FROM users WHERE username='demo_warehouse'),
 CASE WHEN s.status IN ('APPROVED','REJECTED') THEN (SELECT id FROM users WHERE username='demo_owner') END,
 cfg.end_date+TIME '22:00',cfg.end_date+TIME '22:30'
FROM demo_config cfg CROSS JOIN (VALUES ('DRAFT'),('PENDING_APPROVAL'),('APPROVED'),('REJECTED')) s(status)
JOIN demo_warehouses w ON w.n=1 ON CONFLICT(code) DO NOTHING;
INSERT INTO stocktake_items(stocktake_id,variant_id,system_quantity,actual_quantity,difference)
SELECT st.id,v.id,bal.qty,
 CASE WHEN st.status='DRAFT' AND v.n>5 THEN NULL WHEN st.status='APPROVED' AND v.n<=5 THEN 2
      ELSE greatest(bal.qty+CASE WHEN v.n%3=0 THEN -1 ELSE 0 END,0) END,
 CASE WHEN st.status='DRAFT' AND v.n>5 THEN 0 WHEN st.status='APPROVED' AND v.n<=5 THEN 2-bal.qty
      ELSE greatest(bal.qty+CASE WHEN v.n%3=0 THEN -1 ELSE 0 END,0)-bal.qty END
FROM stocktakes st CROSS JOIN demo_variants v
CROSS JOIN LATERAL (SELECT coalesce(sum(sm.quantity),0) qty FROM stock_movements sm
 WHERE sm.variant_id=v.id AND sm.warehouse_id=st.warehouse_id AND sm.created_at<st.created_at) bal
WHERE st.code LIKE 'DM-KK-%' AND v.n<=12 AND NOT EXISTS
 (SELECT 1 FROM stocktake_items i WHERE i.stocktake_id=st.id AND i.variant_id=v.id);
INSERT INTO stock_movements(variant_id,warehouse_id,type,quantity,reference_type,reference_id,note,created_at,created_by)
SELECT i.variant_id,st.warehouse_id,'ADJUSTMENT',i.difference,'STOCKTAKE',st.id,'Điều chỉnh theo kiểm kê demo',st.updated_at,st.approved_by
FROM stocktake_items i JOIN stocktakes st ON st.id=i.stocktake_id
WHERE st.code='DM-KK-APPROVED' AND st.status='APPROVED' AND i.difference<>0 AND NOT EXISTS
 (SELECT 1 FROM stock_movements sm WHERE sm.reference_type='STOCKTAKE' AND sm.reference_id=st.id AND sm.variant_id=i.variant_id);

-- 6. Staff, attendance, leaves and monthly payroll. Follow existing application rules.
CREATE TEMP TABLE demo_employees ON COMMIT DROP AS
SELECT n,'DM-NV'||lpad(n::text,3,'0') code,
 (ARRAY['Nguyễn','Trần','Lê','Phạm','Hoàng','Vũ'])[(n-1)%6+1] || ' ' ||
 (ARRAY['Minh Anh','Hoàng Nam','Thu Hà','Đức Huy','Ngọc Lan','Thanh Tâm'])[((n-1)/6)%6+1] full_name,
 (ARRAY['Ban điều hành','Công nghệ','Bán hàng','Kho vận','Kế toán','Nhân sự'])[(n-1)%6+1] department,
 (ARRAY[32000000,22000000,9000000,10000000,16000000,14000000])[(n-1)%6+1]::numeric salary
FROM generate_series(1,36) n;
INSERT INTO employees(code,user_id,full_name,dob,gender,phone,email,department,position,contract_type,start_date,
base_salary,insurance_salary,insurance_join_date,dependents_count,leave_balance)
SELECT e.code,u.id,coalesce(u.full_name,e.full_name),make_date(1985+e.n%15,1+e.n%12,1+e.n%27),
 CASE WHEN e.n%2=0 THEN 'MALE' ELSE 'FEMALE' END,'088900'||lpad(e.n::text,4,'0'),lower(e.code)||'@erp-demo.example',
 e.department,CASE WHEN e.n<=6 THEN 'Trưởng bộ phận' ELSE 'Nhân viên' END,
 CASE WHEN e.n>=34 THEN 'PROBATION' WHEN e.n%3=0 THEN 'FIXED_TERM' ELSE 'INDEFINITE' END,
 cfg.start_date-INTERVAL '1 year',e.salary,e.salary,cfg.start_date-INTERVAL '1 year',e.n%3,12
FROM demo_employees e CROSS JOIN demo_config cfg LEFT JOIN demo_accounts a ON a.n=e.n LEFT JOIN users u USING(username)
ON CONFLICT(code) DO NOTHING;
ALTER TABLE demo_employees ADD COLUMN id BIGINT;
UPDATE demo_employees d SET id=e.id FROM employees e WHERE e.code=d.code;
INSERT INTO attendance_months(period,standard_days,holidays_json)
SELECT to_char(d,'YYYY-MM'),count(*) FILTER (WHERE extract(isodow FROM day)<>7),'[]'
FROM demo_config cfg CROSS JOIN LATERAL generate_series(date_trunc('month',cfg.start_date),date_trunc('month',cfg.end_date),INTERVAL '1 month') d
CROSS JOIN LATERAL generate_series(d,d+INTERVAL '1 month -1 day',INTERVAL '1 day') day
GROUP BY d ON CONFLICT(period) DO NOTHING;
INSERT INTO leave_requests(employee_id,leave_type,start_date,end_date,reason,status,requested_by,approved_by,reject_reason)
SELECT e.id,CASE e.n%4 WHEN 0 THEN 'ANNUAL' WHEN 1 THEN 'UNPAID' WHEN 2 THEN 'SICK' ELSE 'MATERNITY' END,
 cfg.start_date+e.n,cfg.start_date+e.n+CASE e.n%4 WHEN 3 THEN 27 WHEN 1 THEN 2 ELSE 1 END,'DEMO-ERP leave '||e.code,
 CASE e.n%3 WHEN 0 THEN 'APPROVED' WHEN 1 THEN 'PENDING' ELSE 'REJECTED' END,
 (SELECT id FROM users WHERE username='demo_hr'),
 CASE WHEN e.n%3<>1 THEN (SELECT id FROM users WHERE username='demo_owner') END,
 CASE WHEN e.n%3=2 THEN 'Trùng lịch trực demo, đề nghị đổi ngày' END
FROM demo_employees e CROSS JOIN demo_config cfg WHERE e.n<=12 AND NOT EXISTS
 (SELECT 1 FROM leave_requests l WHERE l.employee_id=e.id AND l.reason='DEMO-ERP leave '||e.code);
INSERT INTO attendances(employee_id,work_date,work_amount,check_in,check_out,ot_hours,late_minutes,status)
SELECT e.id,d::date,
 CASE WHEN lv.leave_type IS NOT NULL THEN 0 WHEN hol.is_holiday THEN 1 WHEN (extract(day FROM d)::int+e.n)%23=0 THEN 0 ELSE 1 END,
 CASE WHEN lv.leave_type IS NULL AND NOT hol.is_holiday AND (extract(day FROM d)::int+e.n)%23<>0 THEN TIME '08:00' END,
 CASE WHEN lv.leave_type IS NULL AND NOT hol.is_holiday AND (extract(day FROM d)::int+e.n)%23<>0 THEN TIME '17:00' END,
 CASE WHEN lv.leave_type IS NULL AND NOT hol.is_holiday AND (extract(day FROM d)::int+e.n)%23<>0 AND (extract(day FROM d)::int+e.n)%7=0 THEN 1 ELSE 0 END,0,
 CASE WHEN lv.leave_type='ANNUAL' THEN 'LEAVE' WHEN lv.leave_type IS NOT NULL THEN 'ABSENT'
      WHEN hol.is_holiday THEN 'HOLIDAY' WHEN (extract(day FROM d)::int+e.n)%23=0 THEN 'ABSENT' ELSE 'PRESENT' END
FROM demo_employees e CROSS JOIN demo_config cfg
CROSS JOIN LATERAL generate_series(cfg.start_date,cfg.end_date,INTERVAL '1 day') d
JOIN attendance_months m ON m.period=to_char(d,'YYYY-MM')
CROSS JOIN LATERAL (SELECT EXISTS(SELECT 1 FROM jsonb_array_elements(m.holidays_json::jsonb) h WHERE h->>'date'=to_char(d,'YYYY-MM-DD')) is_holiday) hol
LEFT JOIN leave_requests lv ON lv.employee_id=e.id AND lv.status='APPROVED' AND d::date BETWEEN lv.start_date AND lv.end_date
WHERE extract(isodow FROM d)<>7 OR hol.is_holiday
ON CONFLICT(employee_id,work_date) DO NOTHING;

CREATE FUNCTION pg_temp.demo_rule(k text, d date, fallback numeric) RETURNS numeric LANGUAGE sql STABLE AS $$
 SELECT coalesce((SELECT rule_value FROM salary_rules WHERE rule_key=k AND effective_from<=d
 AND (effective_to IS NULL OR effective_to>=d) ORDER BY effective_from DESC LIMIT 1),fallback)
$$;
CREATE TEMP TABLE demo_payroll_calc ON COMMIT DROP AS
WITH attendance AS (
 SELECT e.id employee_id,m.period,m.standard_days,e.base_salary,e.insurance_salary,e.contract_type,e.dependents_count,
 sum(CASE WHEN a.status='LEAVE' THEN 1 WHEN a.status='ABSENT' THEN 0 ELSE a.work_amount END) work_days,
 sum(a.ot_hours) ot_hours,
 sum(round(a.ot_hours*round(e.base_salary/(m.standard_days*pg_temp.demo_rule('WORK_HOURS_PER_DAY',a.work_date,8)),4)*
 pg_temp.demo_rule(CASE WHEN a.status IN ('HOLIDAY','LEAVE') THEN 'OVERTIME_HOLIDAY_RATE' ELSE 'OVERTIME_NORMAL_RATE' END,
 a.work_date,CASE WHEN a.status IN ('HOLIDAY','LEAVE') THEN 3 ELSE 1.5 END),0)) ot_amount,
 (m.period||'-01')::date+INTERVAL '1 month -1 day' AS period_end
 FROM demo_employees de JOIN employees e ON e.id=de.id JOIN attendances a ON a.employee_id=e.id
 JOIN attendance_months m ON m.period=to_char(a.work_date,'YYYY-MM')
 GROUP BY e.id,m.period,m.standard_days
), income AS (
 SELECT a.*,round(base_salary*work_days/standard_days,0) attendance_salary,500000::numeric allowance,300000::numeric bonus,
 greatest(pg_temp.demo_rule('INSURANCE_FLOOR',period_end::date,2530000),least(coalesce(insurance_salary,base_salary),
 pg_temp.demo_rule('INSURANCE_BHXH_BHYT_CAP',period_end::date,50600000))) insurance_base
 FROM attendance a
), insurance AS (
 SELECT i.*,attendance_salary+ot_amount+allowance+bonus total_income,
 CASE WHEN contract_type='PROBATION' OR standard_days-work_days>=pg_temp.demo_rule('INSURANCE_UNPAID_DAYS_NO_INSURANCE',period_end::date,14)
 THEN 0 ELSE round(insurance_base*pg_temp.demo_rule('INSURANCE_BHXH_BHYT_RATE',period_end::date,0.095)+
 greatest(pg_temp.demo_rule('INSURANCE_FLOOR',period_end::date,2530000),least(coalesce(insurance_salary,base_salary),
 pg_temp.demo_rule('MINIMUM_WAGE_I',period_end::date,5310000)*pg_temp.demo_rule('INSURANCE_BHTN_CAP_MULTIPLIER',period_end::date,20)))*
 pg_temp.demo_rule('INSURANCE_BHTN_RATE',period_end::date,0.01),0) END insurance_deduction
 FROM income i
), taxable AS (
 SELECT i.*,CASE WHEN contract_type='PROBATION' THEN 0 ELSE greatest(total_income-ot_amount-insurance_deduction-
 pg_temp.demo_rule('TAX_SELF_DEDUCTION',period_end::date,15500000)-dependents_count*
 pg_temp.demo_rule('TAX_DEPENDENT_DEDUCTION',period_end::date,6200000),0) END taxable_income
 FROM insurance i
)
SELECT t.*,CASE WHEN contract_type='PROBATION' THEN
 CASE WHEN total_income-ot_amount>=pg_temp.demo_rule('TAX_PROBATION_THRESHOLD',period_end::date,5000000)
 THEN round((total_income-ot_amount)*pg_temp.demo_rule('TAX_PROBATION_RATE',period_end::date,0.1),0) ELSE 0 END
 ELSE round(least(taxable_income,10000000)*0.05+greatest(least(taxable_income-10000000,20000000),0)*0.1+
 greatest(least(taxable_income-30000000,30000000),0)*0.2+greatest(least(taxable_income-60000000,40000000),0)*0.3+
 greatest(taxable_income-100000000,0)*0.35,0) END pit_amount FROM taxable t;
INSERT INTO payrolls(employee_id,period,base_salary,standard_days,work_days,attendance_salary,ot_hours,ot_amount,
 allowance,bonus_amount,total_income,insurance_base,insurance_deduction,taxable_income,pit_amount,net_salary,status,paid_at)
SELECT employee_id,period,base_salary,standard_days,work_days,attendance_salary,ot_hours,ot_amount,allowance,bonus,
 total_income,insurance_base,insurance_deduction,taxable_income,pit_amount,total_income-insurance_deduction-pit_amount,
 CASE WHEN period=to_char(CURRENT_DATE,'YYYY-MM') THEN 'DRAFT'
 WHEN period=to_char(CURRENT_DATE-INTERVAL '1 month','YYYY-MM') THEN 'APPROVED' ELSE 'PAID' END,
 CASE WHEN period<to_char(CURRENT_DATE-INTERVAL '1 month','YYYY-MM') THEN period_end+INTERVAL '5 day 09 hour' END
FROM demo_payroll_calc ON CONFLICT(employee_id,period) DO NOTHING;

-- 7. Reconciliation states; amounts of MATCHED transactions exactly equal invoices.
WITH candidates AS (
 SELECT inv.*,row_number() OVER(ORDER BY inv.created_at,inv.id) n FROM invoices inv
 WHERE inv.code LIKE 'DM-HD-%' AND inv.status='COMPLETED' AND inv.payment_method='TRANSFER'
), selected AS (
 SELECT *,CASE n%5 WHEN 0 THEN 'MATCHED' WHEN 1 THEN 'UNMATCHED' WHEN 2 THEN 'AMOUNT_MISMATCH'
 WHEN 3 THEN 'NEEDS_REFUND' ELSE 'REFUNDED' END AS bank_status FROM candidates WHERE n<=50
)
INSERT INTO bank_transactions(txn_id,reference_code,amount,content,payment_code,bank_time,status,matched_invoice_id,note)
SELECT 'DM-BANK-'||code,'DEMO-'||code,total_amount+CASE WHEN bank_status='AMOUNT_MISMATCH' THEN 50000 ELSE 0 END,
 'Giao dịch ngân hàng giả lập '||code,CASE WHEN bank_status<>'UNMATCHED' THEN code END,
 created_at+INTERVAL '5 minute',bank_status,CASE WHEN bank_status<>'UNMATCHED' THEN id END,
 'DEMO-ERP; không phải giao dịch ngân hàng thật' FROM selected ON CONFLICT(txn_id) DO NOTHING;

-- Attachments need actual MinIO objects; legacy ERP chat tables belong to AI history.
-- They are intentionally not populated with dangling files or fabricated conversations.
COMMIT;
