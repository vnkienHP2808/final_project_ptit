-- =====================================================================
-- Script khởi tạo database SmallBiz Manager (PostgreSQL 15+)
-- Đủ 23 bảng theo tài liệu "GiaiThich_CoSoDuLieu_Full_v3".
-- File này được mount vào /docker-entrypoint-initdb.d/ của container
-- Postgres nên CHỈ CHẠY 1 LẦN duy nhất khi volume postgres_data còn trống.
-- Muốn chạy lại từ đầu: docker compose down -v  (XÓA HẾT DỮ LIỆU) rồi up lại.
-- =====================================================================

-- ---------------------------------------------------------------------
-- Kiểu enum dùng chung. Riêng users.status dùng enum gốc của Postgres vì
-- entity User ánh xạ native enum; các cột trạng thái khác dùng VARCHAR+CHECK
-- cho dễ thêm giá trị mới sau này (đúng tài liệu thiết kế, mục 0).
-- ---------------------------------------------------------------------
DO $$ BEGIN
    CREATE TYPE user_status AS ENUM ('ACTIVE', 'INACTIVE', 'LOCKED');
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;

-- ============================ PHẦN I =================================
-- 1. company_info — chỉ 1 dòng (ràng buộc CK id = 1)
CREATE TABLE IF NOT EXISTS company_info (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        VARCHAR(255) NOT NULL,
    tax_code    VARCHAR(20)  NOT NULL UNIQUE,
    address     VARCHAR(500),
    phone       VARCHAR(20),
    email       VARCHAR(100),
    bank_bin         VARCHAR(10),
    bank_account_no  VARCHAR(30),
    bank_account_name VARCHAR(100),
    created_at  TIMESTAMP NOT NULL DEFAULT now(),
    updated_at  TIMESTAMP NOT NULL DEFAULT now(),
    CONSTRAINT ck_company_info_single_row CHECK (id = 1)
);

-- 2. users — tài khoản đăng nhập (KHÔNG xóa cứng, dùng status)
CREATE TABLE IF NOT EXISTS users (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name   VARCHAR(255) NOT NULL,
    username    VARCHAR(50)  NOT NULL UNIQUE,
    password    VARCHAR(255) NOT NULL,
    email       VARCHAR(100) NOT NULL UNIQUE,
    phone       VARCHAR(20),
    status      user_status  NOT NULL DEFAULT 'ACTIVE',
    created_at  TIMESTAMP NOT NULL DEFAULT now(),
    created_by  BIGINT REFERENCES users (id),
    updated_at  TIMESTAMP NOT NULL DEFAULT now(),
    updated_by  BIGINT REFERENCES users (id)
);

-- 3. roles — danh mục vai trò (định danh bằng code)
CREATE TABLE IF NOT EXISTS roles (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        VARCHAR(100) NOT NULL,
    code        VARCHAR(50)  NOT NULL UNIQUE,
    description VARCHAR(500),
    created_at  TIMESTAMP NOT NULL DEFAULT now(),
    updated_at  TIMESTAMP NOT NULL DEFAULT now()
);

-- 16. tax_categories — danh mục thuế suất (tạo sớm vì products tham chiếu)
-- "Phiên bản hóa": cùng một tên có thể có nhiều dòng theo từng khoảng hiệu lực
CREATE TABLE IF NOT EXISTS tax_categories (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        VARCHAR(100) NOT NULL,
    rate        DECIMAL(5, 2) NOT NULL CONSTRAINT ck_tax_categories_rate CHECK (rate >= 0 AND rate <= 100),
    effective_from DATE NOT NULL,
    effective_to   DATE CONSTRAINT ck_tax_categories_dates CHECK (effective_to IS NULL OR effective_to >= effective_from),
    description TEXT,
    created_at  TIMESTAMP NOT NULL DEFAULT now(),
    updated_at  TIMESTAMP NOT NULL DEFAULT now(),
    CONSTRAINT uq_tax_categories_name_from UNIQUE (name, effective_from)
);

-- ============================ PHẦN II ================================
-- 5. warehouses — danh sách kho (đúng 1 kho mặc định)
CREATE TABLE IF NOT EXISTS warehouses (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        VARCHAR(255) NOT NULL UNIQUE,
    address     VARCHAR(500),
    is_default  BOOLEAN NOT NULL DEFAULT false,
    created_at  TIMESTAMP NOT NULL DEFAULT now(),
    updated_at  TIMESTAMP NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_warehouses_single_default
    ON warehouses (is_default) WHERE is_default = true;

-- 8. suppliers — nhà cung cấp
CREATE TABLE IF NOT EXISTS suppliers (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code            VARCHAR(20) NOT NULL UNIQUE,
    name            VARCHAR(255) NOT NULL,
    tax_code        VARCHAR(20) UNIQUE,
    address         VARCHAR(500),
    phone           VARCHAR(20),
    email           VARCHAR(100),
    contact_person  VARCHAR(255),
    payment_term    VARCHAR(20) NOT NULL DEFAULT 'COD'
        CONSTRAINT ck_suppliers_pay_term CHECK (payment_term IN ('COD', 'NET_30', 'NET_60')),
    opening_balance DECIMAL(15, 2) NOT NULL DEFAULT 0 CONSTRAINT ck_suppliers_opening CHECK (opening_balance >= 0),
    status          VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'
        CONSTRAINT ck_suppliers_status CHECK (status IN ('ACTIVE', 'INACTIVE')),
    created_at      TIMESTAMP NOT NULL DEFAULT now(),
    updated_at      TIMESTAMP NOT NULL DEFAULT now()
);

-- 13. customers — khách hàng
CREATE TABLE IF NOT EXISTS customers (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code            VARCHAR(20) NOT NULL UNIQUE,
    name            VARCHAR(255) NOT NULL,
    phone           VARCHAR(20) UNIQUE,
    email           VARCHAR(100),
    address         VARCHAR(500),
    customer_group  VARCHAR(30) NOT NULL DEFAULT 'RETAIL'
        CONSTRAINT ck_customers_group CHECK (customer_group IN ('RETAIL', 'WHOLESALE', 'VIP')),
    point           INTEGER NOT NULL DEFAULT 0 CONSTRAINT ck_customers_point CHECK (point >= 0),
    note            VARCHAR(500),
    is_deleted      BOOLEAN NOT NULL DEFAULT false,
    created_at      TIMESTAMP NOT NULL DEFAULT now(),
    updated_at      TIMESTAMP NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_customers_phone ON customers (phone);

-- customer_group_policies — cấu hình chiết khấu theo nhóm khách hàng
CREATE TABLE IF NOT EXISTS customer_group_policies (
    id                      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_group          VARCHAR(30) NOT NULL UNIQUE
        CONSTRAINT ck_cgp_group CHECK (customer_group IN ('RETAIL', 'WHOLESALE', 'VIP')),
    default_discount_rate   DECIMAL(5, 2) NOT NULL DEFAULT 0
        CONSTRAINT ck_cgp_def_rate CHECK (default_discount_rate BETWEEN 0 AND 100),
    default_discount_amount DECIMAL(15, 2)
        CONSTRAINT ck_cgp_def_amt CHECK (default_discount_amount IS NULL OR default_discount_amount >= 0),
    max_discount_rate       DECIMAL(5, 2)
        CONSTRAINT ck_cgp_max_rate CHECK (max_discount_rate IS NULL OR max_discount_rate BETWEEN 0 AND 100),
    created_at              TIMESTAMP NOT NULL DEFAULT now(),
    updated_at              TIMESTAMP NOT NULL DEFAULT now()
);

-- Seed default policies
INSERT INTO customer_group_policies (customer_group, default_discount_rate, max_discount_rate)
VALUES
    ('RETAIL', 0, 10),
    ('WHOLESALE', 10, 30),
    ('VIP', 15, 50)
ON CONFLICT (customer_group) DO NOTHING;

-- 6. categories — danh mục sản phẩm (thay cho gõ tự do)
CREATE TABLE IF NOT EXISTS categories (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name            VARCHAR(100) NOT NULL UNIQUE,
    max_discount_rate DECIMAL(5, 2) CONSTRAINT ck_categories_max_disc CHECK (max_discount_rate IS NULL OR max_discount_rate BETWEEN 0 AND 100),
    created_at      TIMESTAMP NOT NULL DEFAULT now(),
    updated_at      TIMESTAMP NOT NULL DEFAULT now()
);

-- 7. products — dòng sản phẩm gốc (category_id FK từ bản v3.1)
CREATE TABLE IF NOT EXISTS products (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name            VARCHAR(255) NOT NULL,
    description     TEXT,
    category_id     BIGINT REFERENCES categories (id),
    unit            VARCHAR(50) NOT NULL,
    tax_category_id BIGINT NOT NULL REFERENCES tax_categories (id),
    max_discount_rate DECIMAL(5, 2) CONSTRAINT ck_products_max_disc CHECK (max_discount_rate IS NULL OR max_discount_rate BETWEEN 0 AND 100),
    is_deleted      BOOLEAN NOT NULL DEFAULT false,
    created_at      TIMESTAMP NOT NULL DEFAULT now(),
    updated_at      TIMESTAMP NOT NULL DEFAULT now()
);

-- 7. product_variants — biến thể bán và theo dõi tồn kho thực tế
CREATE TABLE IF NOT EXISTS product_variants (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id      BIGINT NOT NULL REFERENCES products (id),
    sku             VARCHAR(50)  NOT NULL UNIQUE,
    barcode         VARCHAR(50) UNIQUE,
    variant_name    VARCHAR(255) NOT NULL,
    attributes      JSONB,
    cost_price      DECIMAL(15, 2) NOT NULL DEFAULT 0 CONSTRAINT ck_variants_cost CHECK (cost_price >= 0),
    sale_price      DECIMAL(15, 2) NOT NULL DEFAULT 0 CONSTRAINT ck_variants_price CHECK (sale_price >= 0),
    minimum_stock   DECIMAL(15, 3) NOT NULL DEFAULT 0 CONSTRAINT ck_variants_min_stock CHECK (minimum_stock >= 0),
    is_deleted      BOOLEAN NOT NULL DEFAULT false,
    created_at      TIMESTAMP NOT NULL DEFAULT now(),
    updated_at      TIMESTAMP NOT NULL DEFAULT now()
);

-- 4. user_roles — nối nhiều-nhiều (thu hồi hết khi hủy tài khoản)
CREATE TABLE IF NOT EXISTS user_roles (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id     BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    role_id     BIGINT NOT NULL REFERENCES roles (id),
    created_at  TIMESTAMP NOT NULL DEFAULT now(),
    CONSTRAINT uk_user_roles_user_role UNIQUE (user_id, role_id)
);

-- 9. purchase_orders — hóa đơn nhập hàng
CREATE TABLE IF NOT EXISTS purchase_orders (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    supplier_id     BIGINT NOT NULL REFERENCES suppliers (id),
    warehouse_id    BIGINT NOT NULL REFERENCES warehouses (id),
    code            VARCHAR(30) NOT NULL UNIQUE,
    supplier_invoice_no VARCHAR(100),
    note            VARCHAR(500),
    date            DATE NOT NULL,
    due_date        DATE,
    paid_amount     DECIMAL(15, 2) NOT NULL DEFAULT 0 CONSTRAINT ck_po_paid CHECK (paid_amount >= 0),
    payment_status  VARCHAR(20) NOT NULL DEFAULT 'UNPAID'
        CONSTRAINT ck_po_pay_status CHECK (payment_status IN ('UNPAID', 'PARTIAL', 'PAID')),
    status          VARCHAR(30) NOT NULL DEFAULT 'DRAFT'
        CONSTRAINT ck_purchase_orders_status CHECK (status IN ('DRAFT', 'COMPLETED', 'CANCELLED')),
    subtotal        DECIMAL(15, 2) NOT NULL DEFAULT 0,
    tax_amount      DECIMAL(15, 2) NOT NULL DEFAULT 0,
    total_amount    DECIMAL(15, 2) NOT NULL DEFAULT 0,
    created_at      TIMESTAMP NOT NULL DEFAULT now(),
    created_by      BIGINT NOT NULL REFERENCES users (id)
);

-- 25. supplier_payments — phiếu chi trả nhà cung cấp (UC10)
CREATE TABLE IF NOT EXISTS supplier_payments (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code            VARCHAR(30) NOT NULL UNIQUE,
    supplier_id     BIGINT NOT NULL REFERENCES suppliers (id),
    amount          DECIMAL(15, 2) NOT NULL CONSTRAINT ck_sp_amount CHECK (amount > 0),
    payment_method  VARCHAR(20) NOT NULL
        CONSTRAINT ck_sp_method CHECK (payment_method IN ('CASH', 'TRANSFER')),
    payment_date    DATE NOT NULL,
    note            VARCHAR(500),
    kind            VARCHAR(20) NOT NULL
        CONSTRAINT ck_sp_kind CHECK (kind IN ('ORDER', 'OPENING')),
    created_at      TIMESTAMP NOT NULL DEFAULT now(),
    created_by      BIGINT NOT NULL REFERENCES users (id)
);
-- 26. supplier_payment_allocations — chi tiết phân bổ phiếu chi (UC10)
CREATE TABLE IF NOT EXISTS supplier_payment_allocations (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payment_id          BIGINT NOT NULL REFERENCES supplier_payments (id) ON DELETE CASCADE,
    purchase_order_id   BIGINT NOT NULL REFERENCES purchase_orders (id),
    amount              DECIMAL(15, 2) NOT NULL CONSTRAINT ck_spa_amount CHECK (amount > 0)
);
-- DB cũ chưa có cột kind: thêm + backfill theo allocation hiện có
-- (đặt sau khi tạo bảng allocations vì UPDATE tham chiếu tới nó;
-- DB mới bảng rỗng nên UPDATE là no-op)
ALTER TABLE supplier_payments ADD COLUMN IF NOT EXISTS kind VARCHAR(20);
UPDATE supplier_payments sp SET kind = CASE
        WHEN EXISTS (SELECT 1 FROM supplier_payment_allocations a WHERE a.payment_id = sp.id)
        THEN 'ORDER' ELSE 'OPENING' END
WHERE sp.kind IS NULL;
ALTER TABLE supplier_payments ALTER COLUMN kind SET NOT NULL;
ALTER TABLE supplier_payments DROP CONSTRAINT IF EXISTS ck_sp_kind;
ALTER TABLE supplier_payments ADD CONSTRAINT ck_sp_kind CHECK (kind IN ('ORDER', 'OPENING'));

-- 10. purchase_order_items — chi tiết hóa đơn nhập
CREATE TABLE IF NOT EXISTS purchase_order_items (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    purchase_order_id   BIGINT NOT NULL REFERENCES purchase_orders (id) ON DELETE CASCADE,
    variant_id          BIGINT NOT NULL REFERENCES product_variants (id),
    quantity            DECIMAL(15, 3) NOT NULL CONSTRAINT ck_poi_quantity CHECK (quantity > 0),
    unit_cost           DECIMAL(15, 2) NOT NULL CONSTRAINT ck_poi_cost CHECK (unit_cost >= 0),
    tax_category_id     BIGINT NOT NULL REFERENCES tax_categories (id),
    tax_rate            DECIMAL(5, 2) NOT NULL DEFAULT 0 CONSTRAINT ck_poi_tax_rate CHECK (tax_rate >= 0 AND tax_rate <= 100),
    tax_amount          DECIMAL(15, 2) NOT NULL DEFAULT 0,
    line_total          DECIMAL(15, 2) NOT NULL
);

-- 14. invoices — hóa đơn bán hàng (kiêm hàng trả lại qua type)
CREATE TABLE IF NOT EXISTS invoices (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code            VARCHAR(30) NOT NULL UNIQUE,
    customer_id     BIGINT REFERENCES customers (id),
    warehouse_id    BIGINT NOT NULL REFERENCES warehouses (id),
    type            VARCHAR(30) NOT NULL DEFAULT 'SALE'
        CONSTRAINT ck_invoices_type CHECK (type IN ('SALE', 'RETURN')),
    subtotal        DECIMAL(15, 2) NOT NULL DEFAULT 0,
    discount_amount DECIMAL(15, 2) NOT NULL DEFAULT 0 CONSTRAINT ck_invoices_discount CHECK (discount_amount >= 0),
    tax_amount      DECIMAL(15, 2) NOT NULL DEFAULT 0,
    total_amount    DECIMAL(15, 2) NOT NULL DEFAULT 0,
    payment_method  VARCHAR(20) CONSTRAINT ck_invoices_pay_method CHECK (payment_method IS NULL OR payment_method IN ('CASH', 'TRANSFER')),
    status          VARCHAR(30) NOT NULL DEFAULT 'DRAFT'
        CONSTRAINT ck_invoices_status CHECK (status IN ('DRAFT', 'COMPLETED', 'CANCELLED')),
    created_at      TIMESTAMP NOT NULL DEFAULT now(),
    created_by      BIGINT NOT NULL REFERENCES users (id)
);
CREATE INDEX IF NOT EXISTS ix_invoices_created_at ON invoices (created_at);

-- 15. invoice_items — chi tiết dòng hóa đơn
CREATE TABLE IF NOT EXISTS invoice_items (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    invoice_id      BIGINT NOT NULL REFERENCES invoices (id) ON DELETE CASCADE,
    variant_id      BIGINT NOT NULL REFERENCES product_variants (id),
    quantity        DECIMAL(15, 3) NOT NULL CONSTRAINT ck_ii_quantity CHECK (quantity > 0),
    unit_price      DECIMAL(15, 2) NOT NULL CONSTRAINT ck_ii_price CHECK (unit_price >= 0),
    discount_rate   DECIMAL(5, 2) NOT NULL DEFAULT 0 CONSTRAINT ck_ii_disc_rate CHECK (discount_rate >= 0 AND discount_rate <= 50),
    discount_amount DECIMAL(15, 2) NOT NULL DEFAULT 0 CONSTRAINT ck_ii_disc_amt CHECK (discount_amount >= 0),
    tax_category_id BIGINT NOT NULL REFERENCES tax_categories (id),
    tax_rate        DECIMAL(5, 2) NOT NULL DEFAULT 0 CONSTRAINT ck_ii_tax_rate CHECK (tax_rate >= 0 AND tax_rate <= 100),
    tax_amount      DECIMAL(15, 2) NOT NULL DEFAULT 0,
    line_total      DECIMAL(15, 2) NOT NULL
);

-- 11. stock_movements — sổ biến động kho (chỉ thêm, không sửa/xóa)
CREATE TABLE IF NOT EXISTS stock_movements (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    variant_id      BIGINT NOT NULL REFERENCES product_variants (id),
    warehouse_id    BIGINT NOT NULL REFERENCES warehouses (id),
    type            VARCHAR(30) NOT NULL
        CONSTRAINT ck_stock_movements_type CHECK (type IN ('IN', 'OUT', 'ADJUSTMENT', 'RETURN', 'TRANSFER_IN', 'TRANSFER_OUT')),
    quantity        DECIMAL(15, 3) NOT NULL CONSTRAINT ck_stock_movements_qty CHECK (quantity <> 0),
    reference_type  VARCHAR(30),
    reference_id    BIGINT,
    note            VARCHAR(500),
    created_at      TIMESTAMP NOT NULL DEFAULT now(),
    created_by      BIGINT NOT NULL REFERENCES users (id)
);
CREATE INDEX IF NOT EXISTS ix_stock_movements_variant_warehouse
    ON stock_movements (variant_id, warehouse_id);

-- 12. stock_transfers — phiếu chuyển kho
CREATE TABLE IF NOT EXISTS stock_transfers (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    variant_id          BIGINT NOT NULL REFERENCES product_variants (id),
    quantity            DECIMAL(15, 3) NOT NULL CONSTRAINT ck_st_quantity CHECK (quantity > 0),
    from_warehouse_id   BIGINT NOT NULL REFERENCES warehouses (id),
    to_warehouse_id     BIGINT NOT NULL REFERENCES warehouses (id),
    status              VARCHAR(30) NOT NULL DEFAULT 'PENDING'
        CONSTRAINT ck_st_status CHECK (status IN ('PENDING', 'COMPLETED', 'CANCELLED')),
    created_at          TIMESTAMP NOT NULL DEFAULT now(),
    created_by          BIGINT NOT NULL REFERENCES users (id),
    CONSTRAINT ck_st_different_warehouses CHECK (from_warehouse_id <> to_warehouse_id)
);

-- 27. stocktakes — phiếu kiểm kê kho (UC6)
CREATE TABLE IF NOT EXISTS stocktakes (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code            VARCHAR(30) NOT NULL UNIQUE,
    warehouse_id    BIGINT NOT NULL REFERENCES warehouses (id),
    stocktake_date  DATE NOT NULL,
    status          VARCHAR(20) NOT NULL DEFAULT 'DRAFT'
        CONSTRAINT ck_stocktakes_status CHECK (status IN ('DRAFT', 'PENDING_APPROVAL', 'APPROVED', 'REJECTED')),
    note            VARCHAR(500),
    reject_reason   VARCHAR(500),
    created_by      BIGINT NOT NULL REFERENCES users (id),
    approved_by     BIGINT REFERENCES users (id),
    created_at      TIMESTAMP NOT NULL DEFAULT now(),
    updated_at      TIMESTAMP NOT NULL DEFAULT now()
);

-- DB cũ tạo từ init.sql trước đây có cột decided_by: đảm bảo approved_by tồn tại
ALTER TABLE stocktakes ADD COLUMN IF NOT EXISTS approved_by BIGINT REFERENCES users (id);

-- 28. stocktake_items — chi tiết chênh lệch kiểm kê (UC6)
CREATE TABLE IF NOT EXISTS stocktake_items (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    stocktake_id        BIGINT NOT NULL REFERENCES stocktakes (id) ON DELETE CASCADE,
    variant_id          BIGINT NOT NULL REFERENCES product_variants (id),
    system_quantity     DECIMAL(15, 3) NOT NULL,
    actual_quantity     DECIMAL(15, 3) CONSTRAINT ck_sti_actual CHECK (actual_quantity IS NULL OR actual_quantity >= 0),
    difference          DECIMAL(15, 3) NOT NULL
);

-- ============================ PHẦN IV ================================
-- 17. employees — hồ sơ nhân sự
CREATE TABLE IF NOT EXISTS employees (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code            VARCHAR(20) NOT NULL UNIQUE,
    user_id         BIGINT UNIQUE REFERENCES users (id),
    full_name       VARCHAR(255) NOT NULL,
    dob             DATE,
    gender          VARCHAR(10) CONSTRAINT ck_employees_gender CHECK (gender IS NULL OR gender IN ('MALE', 'FEMALE', 'OTHER')),
    id_number       VARCHAR(20) UNIQUE,
    address         VARCHAR(500),
    phone           VARCHAR(20),
    email           VARCHAR(100),
    department      VARCHAR(100),
    position        VARCHAR(100),
    contract_type   VARCHAR(30) NOT NULL
        CONSTRAINT ck_employees_contract CHECK (contract_type IN ('PROBATION', 'FIXED_TERM', 'INDEFINITE')),
    start_date      DATE NOT NULL,
    end_date        DATE,
    base_salary     DECIMAL(15, 2) NOT NULL CONSTRAINT ck_employees_salary CHECK (base_salary >= 0),
    insurance_no    VARCHAR(30),
    insurance_join_date DATE,
    personal_tax_code VARCHAR(20),
    bank_account    VARCHAR(50),
    leave_balance   DECIMAL(5, 1) NOT NULL DEFAULT 12 CONSTRAINT ck_employees_leave CHECK (leave_balance >= 0),
    is_deleted      BOOLEAN NOT NULL DEFAULT false,
    created_at      TIMESTAMP NOT NULL DEFAULT now(),
    updated_at      TIMESTAMP NOT NULL DEFAULT now(),
    CONSTRAINT ck_employees_dates CHECK (end_date IS NULL OR end_date >= start_date)
);

-- 18. attendances — chấm công (1 nhân viên 1 dòng/ngày)
CREATE TABLE IF NOT EXISTS attendances (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id BIGINT NOT NULL REFERENCES employees (id),
    work_date   DATE NOT NULL,
    work_amount DECIMAL(3, 1) NOT NULL DEFAULT 1 CONSTRAINT ck_att_work CHECK (work_amount >= 0 AND work_amount <= 1),
    check_in    TIME,
    check_out   TIME,
    ot_hours    DECIMAL(5, 2) NOT NULL DEFAULT 0 CONSTRAINT ck_att_ot CHECK (ot_hours >= 0),
    status      VARCHAR(30) NOT NULL
        CONSTRAINT ck_att_status CHECK (status IN ('PRESENT', 'ABSENT', 'LEAVE', 'HOLIDAY')),
    created_at  TIMESTAMP NOT NULL DEFAULT now(),
    CONSTRAINT uq_attendances_employee_date UNIQUE (employee_id, work_date)
);
CREATE INDEX IF NOT EXISTS ix_attendances_employee_date
    ON attendances (employee_id, work_date);

-- UC17 chấm công: phút muộn/sớm giữ cột cho tương thích dữ liệu cũ
-- (bản rút gọn không suy từ máy quẹt nên luôn 0, chỉ xem)
ALTER TABLE attendances ADD COLUMN IF NOT EXISTS late_minutes INTEGER NOT NULL DEFAULT 0;
ALTER TABLE attendances ADD COLUMN IF NOT EXISTS early_leave_minutes INTEGER NOT NULL DEFAULT 0;

-- UC17 rút gọn: khóa công suy từ bảng lương (tháng có lương APPROVED/PAID
-- thì không sửa công), không dùng bảng chốt riêng attendance_periods.
-- UC19 rút gọn: chỉ lương tháng, không ca làm việc (bỏ work_shifts/shift_id).
-- DB cũ đã chạy bản trước thì dọn tại đây: bỏ cột tham chiếu trước rồi mới bỏ bảng.
ALTER TABLE employees DROP COLUMN IF EXISTS shift_id;
DROP TABLE IF EXISTS attendance_periods;
DROP TABLE IF EXISTS work_shifts;

-- UC17: ngày công chuẩn tự tính = số ngày trong tháng - số ngày nghỉ hằng tuần
-- (Điều 111 BLLĐ 2019), người dùng vẫn sửa tay được; bảng lương lấy đây làm mẫu số.
-- Lịch lễ/Tết của tháng lưu JSON ở holidays_json; lễ vẫn được tính 1 công hưởng
-- nguyên lương (Điều 112 BLLĐ 2019) nên không bị trừ khỏi ngày công chuẩn.
CREATE TABLE IF NOT EXISTS attendance_months (
    period        VARCHAR(7) PRIMARY KEY,
    standard_days INTEGER NOT NULL DEFAULT 26,
    holidays_json TEXT NOT NULL DEFAULT '[]',
    created_at    TIMESTAMP NOT NULL DEFAULT now(),
    updated_at    TIMESTAMP NOT NULL DEFAULT now(),
    CONSTRAINT ck_att_month_format CHECK (period ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'),
    CONSTRAINT ck_att_month_days CHECK (standard_days >= 1 AND standard_days <= 31)
);
ALTER TABLE attendance_months ADD COLUMN IF NOT EXISTS holidays_json TEXT NOT NULL DEFAULT '[]';

-- UC17: thứ nghỉ hằng tuần cố định của công ty (Điều 111 BLLĐ 2019),
-- CSV tên DayOfWeek, mặc định nghỉ Chủ nhật
ALTER TABLE company_info ADD COLUMN IF NOT EXISTS weekly_rest_days VARCHAR(50) NOT NULL DEFAULT 'SUNDAY';

-- 19. salary_rules — quy tắc lương có hiệu lực theo thời gian.
-- Key không có dòng hiệu lực tại ngày tính lương thì dùng mặc định
-- application.yaml -> payroll.* (xem SalaryRuleService).
CREATE TABLE IF NOT EXISTS salary_rules (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    rule_type       VARCHAR(30) NOT NULL
        CONSTRAINT ck_salary_rules_type CHECK (rule_type IN
            ('MINIMUM_WAGE', 'INSURANCE', 'TAX', 'OVERTIME', 'WORK')),
    rule_key        VARCHAR(50) NOT NULL,
    rule_value      DECIMAL(15, 4) NOT NULL
        CONSTRAINT ck_salary_rules_value CHECK (rule_value >= 0),
    unit            VARCHAR(20) NOT NULL
        CONSTRAINT ck_salary_rules_unit CHECK (unit IN
            ('VND', 'RATE', 'MULTIPLIER', 'DAYS', 'HOURS')),
    effective_from  DATE NOT NULL,
    effective_to    DATE,
    description     TEXT,
    created_at      TIMESTAMP NOT NULL DEFAULT now(),
    updated_at      TIMESTAMP NOT NULL DEFAULT now(),
    CONSTRAINT uq_salary_rules UNIQUE (rule_type, rule_key, effective_from),
    CONSTRAINT ck_salary_rules_dates CHECK (effective_to IS NULL OR effective_to >= effective_from)
);
CREATE INDEX IF NOT EXISTS ix_salary_rules_lookup
    ON salary_rules (rule_type, rule_key, effective_from, effective_to);
-- DB cũ từng có bảng này với precision nhỏ hơn: nới kiểu để khớp entity
ALTER TABLE salary_rules ALTER COLUMN rule_value TYPE DECIMAL(15, 4);

-- 20. payrolls — bảng lương theo kỳ (UC19: lương tháng 8 bước; có tiền làm thêm BAN NGÀY
-- theo hệ số 150%/200%/300% — Đ.98 BLLĐ 2019; làm thêm ban đêm không thuộc phạm vi UC19)
CREATE TABLE IF NOT EXISTS payrolls (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id         BIGINT NOT NULL REFERENCES employees (id),
    period              VARCHAR(7) NOT NULL,
    base_salary         DECIMAL(15, 2) NOT NULL,
    standard_days       INTEGER NOT NULL DEFAULT 26,
    work_days           DECIMAL(5, 1) NOT NULL DEFAULT 0,
    attendance_salary   DECIMAL(15, 2) NOT NULL DEFAULT 0,
    ot_hours            DECIMAL(5, 2) NOT NULL DEFAULT 0,
    ot_amount           DECIMAL(15, 2) NOT NULL DEFAULT 0,
    allowance           DECIMAL(15, 2) NOT NULL DEFAULT 0,
    bonus_amount        DECIMAL(15, 2) NOT NULL DEFAULT 0,
    total_income        DECIMAL(15, 2) NOT NULL DEFAULT 0,
    insurance_base      DECIMAL(15, 2) NOT NULL DEFAULT 0,
    insurance_deduction DECIMAL(15, 2) NOT NULL DEFAULT 0,
    taxable_income      DECIMAL(15, 2) NOT NULL DEFAULT 0,
    pit_amount          DECIMAL(15, 2) NOT NULL DEFAULT 0,
    other_deduction     DECIMAL(15, 2) NOT NULL DEFAULT 0,
    net_salary          DECIMAL(15, 2) NOT NULL DEFAULT 0,
    status              VARCHAR(30) NOT NULL DEFAULT 'DRAFT'
        CONSTRAINT ck_payrolls_status CHECK (status IN ('DRAFT', 'APPROVED', 'PAID')),
    paid_at             TIMESTAMP,
    created_at          TIMESTAMP NOT NULL DEFAULT now(),
    updated_at          TIMESTAMP NOT NULL DEFAULT now(),
    CONSTRAINT uq_payrolls_employee_period UNIQUE (employee_id, period)
);
-- DB đã có từ trước: thêm cột mới chạy lại an toàn
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS standard_days INTEGER NOT NULL DEFAULT 26;
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS work_days DECIMAL(5, 1) NOT NULL DEFAULT 0;
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS ot_hours DECIMAL(5, 2) NOT NULL DEFAULT 0;
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS bonus_amount DECIMAL(15, 2) NOT NULL DEFAULT 0;
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS total_income DECIMAL(15, 2) NOT NULL DEFAULT 0;
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS insurance_base DECIMAL(15, 2) NOT NULL DEFAULT 0;
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS taxable_income DECIMAL(15, 2) NOT NULL DEFAULT 0;
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS pit_amount DECIMAL(15, 2) NOT NULL DEFAULT 0;
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS paid_at TIMESTAMP;
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP NOT NULL DEFAULT now();
-- UC19: bỏ trạng thái PENDING_APPROVAL thừa (luồng duyệt: DRAFT -> APPROVED -> PAID)
ALTER TABLE payrolls DROP CONSTRAINT IF EXISTS ck_payrolls_status;
-- dữ liệu cũ còn PENDING_APPROVAL thì đưa về DRAFT cho qua được ràng buộc mới
UPDATE payrolls SET status = 'DRAFT' WHERE status NOT IN ('DRAFT', 'APPROVED', 'PAID');
ALTER TABLE payrolls ADD CONSTRAINT ck_payrolls_status CHECK (status IN ('DRAFT', 'APPROVED', 'PAID'));
-- UC19: số người phụ thuộc + lương đóng BHXH riêng (mặc định = lương cơ bản)
ALTER TABLE employees ADD COLUMN IF NOT EXISTS dependents_count INTEGER NOT NULL DEFAULT 0;
ALTER TABLE employees ADD COLUMN IF NOT EXISTS insurance_salary DECIMAL(15, 2);

-- 21b. leave_requests — đơn nghỉ phép (tự đăng ký hoặc quản lý đăng ký hộ)
CREATE TABLE IF NOT EXISTS leave_requests (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id     BIGINT NOT NULL REFERENCES employees (id),
    leave_type      VARCHAR(20) NOT NULL
        CONSTRAINT ck_leave_requests_type CHECK (leave_type IN ('ANNUAL', 'UNPAID', 'SICK', 'MATERNITY')),
    start_date      DATE NOT NULL,
    end_date        DATE NOT NULL,
    reason          VARCHAR(500),
    status          VARCHAR(20) NOT NULL DEFAULT 'PENDING'
        CONSTRAINT ck_leave_requests_status CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED')),
    reject_reason   VARCHAR(500),
    approved_by     BIGINT REFERENCES users (id),
    requested_by    BIGINT REFERENCES users (id),
    created_at      TIMESTAMP NOT NULL DEFAULT now(),
    updated_at      TIMESTAMP NOT NULL DEFAULT now(),
    CONSTRAINT ck_leave_requests_dates CHECK (end_date >= start_date)
);

-- ============================ PHẦN V =================================
-- 21. chat_sessions — phiên hội thoại AI
CREATE TABLE IF NOT EXISTS chat_sessions (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id     BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    title       VARCHAR(255),
    created_at  TIMESTAMP NOT NULL DEFAULT now(),
    updated_at  TIMESTAMP NOT NULL DEFAULT now()
);

-- 22. chat_messages — tin nhắn hội thoại AI
CREATE TABLE IF NOT EXISTS chat_messages (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    chat_session_id BIGINT NOT NULL REFERENCES chat_sessions (id) ON DELETE CASCADE,
    role            VARCHAR(30) NOT NULL
        CONSTRAINT ck_chat_messages_role CHECK (role IN ('USER', 'ASSISTANT')),
    content         TEXT NOT NULL,
    sources         JSONB,
    created_at      TIMESTAMP NOT NULL DEFAULT now()
);

-- 29. bank_transactions — log tiền vào từ webhook SePay (chống retry + đối soát)
CREATE TABLE IF NOT EXISTS bank_transactions (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    txn_id              VARCHAR(100) NOT NULL UNIQUE,
    reference_code      VARCHAR(100),
    amount              DECIMAL(15, 2) NOT NULL CONSTRAINT ck_bt_amount CHECK (amount > 0),
    content             TEXT,
    payment_code        VARCHAR(50),
    bank_time           TIMESTAMP,
    status              VARCHAR(20) NOT NULL DEFAULT 'UNMATCHED'
        CONSTRAINT ck_bt_status CHECK (status IN ('UNMATCHED', 'MATCHED', 'AMOUNT_MISMATCH', 'NEEDS_REFUND')),
    matched_invoice_id  BIGINT REFERENCES invoices (id),
    raw_payload         TEXT,
    created_at          TIMESTAMP NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_bank_transactions_status ON bank_transactions (status);
CREATE INDEX IF NOT EXISTS ix_bank_transactions_payment_code ON bank_transactions (payment_code);

-- ============================ PHẦN VI ================================
-- 23. attachments — file đính kèm (file thật lưu trên MinIO)
CREATE TABLE IF NOT EXISTS attachments (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    entity_type VARCHAR(30) NOT NULL,
    entity_id   BIGINT NOT NULL,
    file_key    VARCHAR(500) NOT NULL UNIQUE,
    file_name   VARCHAR(255) NOT NULL,
    file_type   VARCHAR(30) NOT NULL
        CONSTRAINT ck_attachments_type CHECK (file_type IN ('IMAGE', 'DOCUMENT')),
    file_size   BIGINT NOT NULL CONSTRAINT ck_attachments_size CHECK (file_size > 0),
    is_primary  BOOLEAN NOT NULL DEFAULT false,
    uploaded_by BIGINT NOT NULL REFERENCES users (id),
    created_at  TIMESTAMP NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_attachments_entity
    ON attachments (entity_type, entity_id);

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
    (N'Kế toán', 'ACCOUNTANT', N'Quản lý công nợ, thu chi')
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
ON CONFLICT DO NOTHING;

INSERT INTO categories (name)
VALUES ('Do uong')
ON CONFLICT (name) DO NOTHING;

INSERT INTO warehouses (name, address, is_default)
VALUES ('Kho trung tam', 'Quan 7, TP.HCM', true)
ON CONFLICT (name) DO NOTHING;

INSERT INTO products (name, category_id, unit, tax_category_id)
VALUES ('Nuoc suoi', (SELECT id FROM categories WHERE name = 'Do uong'), 'chai',
    (SELECT id FROM tax_categories WHERE name = 'VAT 10%'));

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
    (SELECT id FROM tax_categories WHERE name = 'VAT 10%'),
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
    (SELECT id FROM tax_categories WHERE name = 'VAT 10%'),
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
    (SELECT id FROM tax_categories WHERE name = 'VAT 10%'),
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
    (SELECT id FROM tax_categories WHERE name = 'VAT 10%'),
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
