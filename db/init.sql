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
CREATE TABLE IF NOT EXISTS tax_categories (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        VARCHAR(100) NOT NULL UNIQUE,
    rate        DECIMAL(5, 2) NOT NULL CONSTRAINT ck_tax_categories_rate CHECK (rate >= 0),
    effective_from DATE NOT NULL,
    effective_to   DATE CONSTRAINT ck_tax_categories_dates CHECK (effective_to IS NULL OR effective_to >= effective_from),
    description TEXT,
    created_at  TIMESTAMP NOT NULL DEFAULT now(),
    updated_at  TIMESTAMP NOT NULL DEFAULT now()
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
    tax_category_id BIGINT REFERENCES tax_categories (id),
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

-- UC17 chấm công: phút muộn/sớm chỉ ghi nhận cho quản lý xem, không trừ công
ALTER TABLE attendances ADD COLUMN IF NOT EXISTS late_minutes INTEGER NOT NULL DEFAULT 0;
ALTER TABLE attendances ADD COLUMN IF NOT EXISTS early_leave_minutes INTEGER NOT NULL DEFAULT 0;

-- UC17 chấm công: chốt/khóa bảng công theo tháng (yyyy-MM)
CREATE TABLE IF NOT EXISTS attendance_periods (
    period       VARCHAR(7) PRIMARY KEY,
    finalized    BOOLEAN NOT NULL DEFAULT false,
    finalized_at TIMESTAMP,
    finalized_by BIGINT REFERENCES users (id),
    created_at   TIMESTAMP NOT NULL DEFAULT now(),
    updated_at   TIMESTAMP NOT NULL DEFAULT now(),
    CONSTRAINT ck_att_period_format CHECK (period ~ '^[0-9]{4}-(0[1-9]|1[0-2])$')
);

-- UC17 chấm công tự động: ca làm việc công ty tự chỉnh, NV nào không gán thì ăn theo ca mặc định
CREATE TABLE IF NOT EXISTS work_shifts (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name                VARCHAR(100) NOT NULL,
    work_start          TIME NOT NULL,
    work_end            TIME NOT NULL,
    lunch_start         TIME,
    lunch_end           TIME,
    standard_hours      DECIMAL(4, 2) NOT NULL DEFAULT 7.5 CONSTRAINT ck_shift_std CHECK (standard_hours > 0),
    half_day_hours      DECIMAL(4, 2) NOT NULL DEFAULT 4 CONSTRAINT ck_shift_half CHECK (half_day_hours > 0),
    grace_late_minutes  INTEGER NOT NULL DEFAULT 10 CONSTRAINT ck_shift_grace CHECK (grace_late_minutes >= 0),
    ot_min_minutes      INTEGER NOT NULL DEFAULT 30 CONSTRAINT ck_shift_otmin CHECK (ot_min_minutes >= 0),
    is_default          BOOLEAN NOT NULL DEFAULT false,
    created_at          TIMESTAMP NOT NULL DEFAULT now(),
    updated_at          TIMESTAMP NOT NULL DEFAULT now(),
    CONSTRAINT ck_shift_times CHECK (work_end <> work_start),
    -- work_end <= work_start nghĩa là ca qua đêm (vd 22:00–06:00)
    CONSTRAINT ck_shift_lunch CHECK (
        (lunch_start IS NULL AND lunch_end IS NULL)
        OR (lunch_start IS NOT NULL AND lunch_end IS NOT NULL AND lunch_end > lunch_start)
    )
);
-- chỉ 1 ca mặc định tại 1 thời điểm, seed chạy lại cũng không đẻ thêm
CREATE UNIQUE INDEX IF NOT EXISTS uq_work_shifts_single_default
    ON work_shifts (is_default) WHERE is_default;
ALTER TABLE employees ADD COLUMN IF NOT EXISTS shift_id BIGINT REFERENCES work_shifts (id);

-- ca mặc định: hành chính 8h-17h30, nghỉ trưa 12h-13h (chuẩn 7.5h, nửa ngày 4h)
INSERT INTO work_shifts (name, work_start, work_end, lunch_start, lunch_end,
    standard_hours, half_day_hours, grace_late_minutes, ot_min_minutes, is_default)
VALUES ('Hanh chinh', '08:00', '17:30', '12:00', '13:00', 7.5, 4, 10, 30, true)
ON CONFLICT (is_default) WHERE is_default DO NOTHING;

-- DB cũ đang chặn ca qua đêm (ck_shift_times cũ): nới ra cho phép work_end <= work_start
ALTER TABLE work_shifts DROP CONSTRAINT IF EXISTS ck_shift_times;
ALTER TABLE work_shifts ADD CONSTRAINT ck_shift_times CHECK (work_end <> work_start);

-- 19. salary_rules — quy tắc tính lương
CREATE TABLE IF NOT EXISTS salary_rules (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    rule_type       VARCHAR(50) NOT NULL,
    rule_key        VARCHAR(50) NOT NULL,
    rule_value      DECIMAL(15, 2) NOT NULL,
    unit            VARCHAR(20) NOT NULL,
    effective_from  DATE NOT NULL,
    effective_to    DATE,
    description     TEXT,
    created_at      TIMESTAMP NOT NULL DEFAULT now(),
    updated_at      TIMESTAMP NOT NULL DEFAULT now(),
    CONSTRAINT uq_salary_rules UNIQUE (rule_type, rule_key, effective_from),
    CONSTRAINT ck_salary_rules_dates CHECK (effective_to IS NULL OR effective_to >= effective_from)
);

-- 20. payrolls — bảng lương theo kỳ
CREATE TABLE IF NOT EXISTS payrolls (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id         BIGINT NOT NULL REFERENCES employees (id),
    period              VARCHAR(7) NOT NULL,
    base_salary         DECIMAL(15, 2) NOT NULL,
    attendance_salary   DECIMAL(15, 2) NOT NULL DEFAULT 0,
    ot_amount           DECIMAL(15, 2) NOT NULL DEFAULT 0,
    allowance           DECIMAL(15, 2) NOT NULL DEFAULT 0,
    insurance_deduction DECIMAL(15, 2) NOT NULL DEFAULT 0,
    other_deduction     DECIMAL(15, 2) NOT NULL DEFAULT 0,
    net_salary          DECIMAL(15, 2) NOT NULL DEFAULT 0,
    status              VARCHAR(30) NOT NULL DEFAULT 'DRAFT'
        CONSTRAINT ck_payrolls_status CHECK (status IN ('DRAFT', 'PENDING_APPROVAL', 'APPROVED', 'PAID')),
    created_at          TIMESTAMP NOT NULL DEFAULT now(),
    CONSTRAINT uq_payrolls_employee_period UNIQUE (employee_id, period)
);

-- 21b. leave_requests — đơn nghỉ phép (tự đăng ký hoặc quản lý đăng ký hộ)
CREATE TABLE IF NOT EXISTS leave_requests (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id     BIGINT NOT NULL REFERENCES employees (id),
    leave_type      VARCHAR(20) NOT NULL
        CONSTRAINT ck_leave_requests_type CHECK (leave_type IN ('ANNUAL', 'UNPAID', 'SICK', 'MATERNITY', 'PERSONAL')),
    start_date      DATE NOT NULL,
    end_date        DATE NOT NULL,
    reason          VARCHAR(500),
    status          VARCHAR(20) NOT NULL DEFAULT 'PENDING'
        CONSTRAINT ck_leave_requests_status CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED', 'CANCELLED')),
    reject_reason   VARCHAR(500),
    approved_by     BIGINT REFERENCES users (id),
    requested_by    BIGINT REFERENCES users (id),
    created_at      TIMESTAMP NOT NULL DEFAULT now(),
    updated_at      TIMESTAMP NOT NULL DEFAULT now(),
    CONSTRAINT ck_leave_requests_dates CHECK (end_date >= start_date)
);

-- Loại nghỉ việc riêng hưởng nguyên lương (Đ115 BLLĐ: kết hôn, tang chế...):
-- DB cũ chỉ có 4 loại nên nới CHECK (DB mới tạo đúng từ đầu nên 2 lệnh này no-op)
ALTER TABLE leave_requests DROP CONSTRAINT IF EXISTS ck_leave_requests_type;
ALTER TABLE leave_requests ADD CONSTRAINT ck_leave_requests_type
    CHECK (leave_type IN ('ANNUAL', 'UNPAID', 'SICK', 'MATERNITY', 'PERSONAL'));

-- Trạng thái hủy đơn đã duyệt (khôi phục quỹ phép + xóa công đã đồng bộ)
ALTER TABLE leave_requests DROP CONSTRAINT IF EXISTS ck_leave_requests_status;
ALTER TABLE leave_requests ADD CONSTRAINT ck_leave_requests_status
    CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED', 'CANCELLED'));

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
ON CONFLICT (name) DO NOTHING;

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

INSERT INTO invoice_items (invoice_id, variant_id, quantity, unit_price, tax_category_id, tax_amount, line_total)
SELECT
    (SELECT id FROM invoices WHERE code = 'HD-TEST-01'),
    (SELECT id FROM product_variants WHERE sku = 'TEST-WATER-500'),
    100, 100000,
    (SELECT id FROM tax_categories WHERE name = 'VAT 10%'),
    1000000, 11000000
WHERE NOT EXISTS (SELECT 1 FROM invoices WHERE code = 'HD-TEST-01' AND id IN (SELECT invoice_id FROM invoice_items));

-- HD-TEST-02: KH-00002 (trả đủ, không công nợ)
INSERT INTO invoices (code, customer_id, warehouse_id, subtotal, tax_amount, total_amount, status, created_by)
VALUES ('HD-TEST-02',
    (SELECT id FROM customers WHERE code = 'KH-00002'),
    (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
    5000000, 500000, 5500000, 'COMPLETED',
    (SELECT id FROM users WHERE username = 'admin'))
ON CONFLICT (code) DO NOTHING;

INSERT INTO invoice_items (invoice_id, variant_id, quantity, unit_price, tax_category_id, tax_amount, line_total)
SELECT
    (SELECT id FROM invoices WHERE code = 'HD-TEST-02'),
    (SELECT id FROM product_variants WHERE sku = 'TEST-WATER-500'),
    50, 100000,
    (SELECT id FROM tax_categories WHERE name = 'VAT 10%'),
    500000, 5500000
WHERE NOT EXISTS (SELECT 1 FROM invoices WHERE code = 'HD-TEST-02' AND id IN (SELECT invoice_id FROM invoice_items));

-- HD-TEST-03: KH-00003 (trả đủ, xóa mềm vẫn được)
INSERT INTO invoices (code, customer_id, warehouse_id, subtotal, tax_amount, total_amount, status, created_by)
VALUES ('HD-TEST-03',
    (SELECT id FROM customers WHERE code = 'KH-00003'),
    (SELECT id FROM warehouses WHERE is_default = true LIMIT 1),
    2000000, 200000, 2200000, 'COMPLETED',
    (SELECT id FROM users WHERE username = 'admin'))
ON CONFLICT (code) DO NOTHING;

INSERT INTO invoice_items (invoice_id, variant_id, quantity, unit_price, tax_category_id, tax_amount, line_total)
SELECT
    (SELECT id FROM invoices WHERE code = 'HD-TEST-03'),
    (SELECT id FROM product_variants WHERE sku = 'TEST-WATER-500'),
    20, 100000,
    (SELECT id FROM tax_categories WHERE name = 'VAT 10%'),
    200000, 2200000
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

INSERT INTO purchase_order_items (purchase_order_id, variant_id, quantity, unit_cost, tax_category_id, tax_amount, line_total)
SELECT
    (SELECT id FROM purchase_orders WHERE code = 'PN-TEST-01'),
    (SELECT id FROM product_variants WHERE sku = 'TEST-WATER-500'),
    100, 100000,
    (SELECT id FROM tax_categories WHERE name = 'VAT 10%'),
    1000000, 11000000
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
-- UC19 Tính lương: số người phụ thuộc + bảng phiếu điều chỉnh lương
-- (ADD COLUMN / CREATE TABLE đều IF NOT EXISTS nên chạy lại an toàn)
-- =====================================================================

ALTER TABLE employees ADD COLUMN IF NOT EXISTS dependents INTEGER NOT NULL DEFAULT 0;

-- Vùng lương tối thiểu nơi nhân viên làm việc (NĐ 293/2025): dữ liệu cũ mặc định vùng I
ALTER TABLE employees ADD COLUMN IF NOT EXISTS region VARCHAR(20) NOT NULL DEFAULT 'VUNG_I';

-- Cá nhân cư trú (true) hay không cư trú (false) để tính thuế TNCN (Luật 109/2025):
-- dữ liệu cũ mặc định là cư trú
ALTER TABLE employees ADD COLUMN IF NOT EXISTS is_resident BOOLEAN NOT NULL DEFAULT true;

-- Hình thức trả lương (BLLĐ Đ90) + đơn giá theo hình thức (đồng/giờ, đồng/ngày):
-- dữ liệu cũ mặc định lương tháng, đơn giá để trống
ALTER TABLE employees ADD COLUMN IF NOT EXISTS pay_basis VARCHAR(20) NOT NULL DEFAULT 'MONTHLY';
ALTER TABLE employees ADD COLUMN IF NOT EXISTS pay_rate DECIMAL(15, 2);

-- Lương chính thức của công việc (đối chiếu lương thử việc tối thiểu 85% — Đ26 BLLĐ)
ALTER TABLE employees ADD COLUMN IF NOT EXISTS official_salary DECIMAL(15, 2);

-- Sản lượng của NV hưởng lương sản phẩm/khoán (1 dòng = 1 mã sản phẩm trong 1 ngày)
CREATE TABLE IF NOT EXISTS production_records (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id     BIGINT NOT NULL REFERENCES employees (id),
    work_date       DATE NOT NULL,
    item_code       VARCHAR(50) NOT NULL,
    item_name       VARCHAR(255),
    quantity        DECIMAL(15, 3) NOT NULL DEFAULT 0 CONSTRAINT ck_prod_qty CHECK (quantity >= 0),
    unit_price      DECIMAL(15, 2) NOT NULL DEFAULT 0 CONSTRAINT ck_prod_price CHECK (unit_price >= 0),
    created_at      TIMESTAMP NOT NULL DEFAULT now(),
    updated_at      TIMESTAMP NOT NULL DEFAULT now(),
    CONSTRAINT uq_production_employee_date_item UNIQUE (employee_id, work_date, item_code)
);
CREATE INDEX IF NOT EXISTS ix_production_employee_date
    ON production_records (employee_id, work_date);

CREATE TABLE IF NOT EXISTS payroll_adjustments (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payroll_id      BIGINT NOT NULL REFERENCES payrolls (id) ON DELETE CASCADE,
    field_name      VARCHAR(50) NOT NULL,
    old_value       DECIMAL(15, 2),
    new_value       DECIMAL(15, 2),
    reason          VARCHAR(500) NOT NULL,
    created_by      BIGINT NOT NULL REFERENCES users (id),
    created_at      TIMESTAMP NOT NULL DEFAULT now()
);

-- DB cũ (dev trước UC19) đang để DECIMAL(10,4) không chứa nổi 11.000.000:
-- đổi kiểu để seed giảm trừ gia cảnh bên dưới insert được (DB mới tạo đúng kiểu từ đầu nên lệnh này no-op)
ALTER TABLE salary_rules ALTER COLUMN rule_value TYPE DECIMAL(15, 2);

-- Quy tắc tính lương mẫu (dev): Nhà nước đổi luật thì sửa seed + effective_to dòng cũ
-- rule_type / rule_key tra theo kỳ lương, lấy dòng effective_from mới nhất còn hiệu lực
INSERT INTO salary_rules (rule_type, rule_key, rule_value, unit, effective_from, description)
VALUES
    -- Bảo hiểm trích theo lương cơ bản (%)
    ('INSURANCE', 'BHXH', 8, 'PERCENT', '2024-01-01', 'BHXH người lao động đóng'),
    ('INSURANCE', 'BHYT', 1.5, 'PERCENT', '2024-01-01', 'BHYT người lao động đóng'),
    ('INSURANCE', 'BHTN', 1, 'PERCENT', '2024-01-01', 'BHTN người lao động đóng'),
    -- Hệ số tăng ca
    ('OT', 'OT_MULTIPLIER', 1.5, 'MULTIPLIER', '2024-01-01', 'Hệ số lương giờ tăng ca ngày thường'),
    -- Phụ cấp cố định hàng tháng (VND)
    ('ALLOWANCE', 'LUNCH', 700000, 'VND', '2024-01-01', 'Phụ cấp ăn trưa'),
    ('ALLOWANCE', 'FUEL', 500000, 'VND', '2024-01-01', 'Phụ cấp xăng xe'),
    ('ALLOWANCE', 'PHONE', 300000, 'VND', '2024-01-01', 'Phụ cấp điện thoại'),
    -- Giảm trừ gia cảnh (VND/tháng)
    ('DEDUCTION', 'SELF', 11000000, 'VND', '2024-01-01', 'Giảm trừ bản thân'),
    ('DEDUCTION', 'DEPENDENT', 4400000, 'VND', '2024-01-01', 'Giảm trừ mỗi người phụ thuộc'),
    -- Số ngày công chuẩn của tháng
    ('CALC', 'WORKDAYS', 26, 'DAYS', '2024-01-01', 'Số ngày công chuẩn để quy lương ngày'),
    -- Trần lương đóng bảo hiểm: 20 lần lương cơ sở (2.340.000 từ 01/07/2024)
    ('CALC', 'INSURANCE_CAP', 46800000, 'VND', '2024-01-01', 'Trần lương đóng BHXH, BHYT'),
    -- Trần lương đóng BHTN riêng: 20 lần lương tối thiểu vùng I (4.960.000 từ 01/07/2024)
    ('CALC', 'BHTN_CAP', 99200000, 'VND', '2024-01-01', 'Trần lương đóng BHTN'),
    -- Biểu thuế TNCN lũy tiến: rule_key = thu nhập chịu thuế tối đa của bậc (VND), rule_value = thuế suất (%)
    ('PIT_BRACKET', '5000000', 5, 'PERCENT', '2024-01-01', 'Bậc 1: đến 5tr'),
    ('PIT_BRACKET', '10000000', 10, 'PERCENT', '2024-01-01', 'Bậc 2: trên 5-10tr'),
    ('PIT_BRACKET', '18000000', 15, 'PERCENT', '2024-01-01', 'Bậc 3: trên 10-18tr'),
    ('PIT_BRACKET', '32000000', 20, 'PERCENT', '2024-01-01', 'Bậc 4: trên 18-32tr'),
    ('PIT_BRACKET', '52000000', 25, 'PERCENT', '2024-01-01', 'Bậc 5: trên 32-52tr'),
    ('PIT_BRACKET', '80000000', 30, 'PERCENT', '2024-01-01', 'Bậc 6: trên 52-80tr'),
    ('PIT_BRACKET', '9999999999', 35, 'PERCENT', '2024-01-01', 'Bậc 7: trên 80tr')
ON CONFLICT (rule_type, rule_key, effective_from) DO NOTHING;

-- Luật 2026: đóng dòng cũ (chạy lại an toàn nhờ điều kiện effective_to IS NULL),
-- thêm dòng mới. Kỳ lương tra theo ngày cuối tháng nên 2 bộ không lẫn nhau.
-- Trần BHXH/BHYT: 20 x lương cơ sở 2.530.000 từ 01/07/2026 (NĐ 161/2026/NĐ-CP)
UPDATE salary_rules SET effective_to = DATE '2026-06-30'
WHERE rule_type = 'CALC' AND rule_key = 'INSURANCE_CAP'
  AND effective_from = DATE '2024-01-01' AND effective_to IS NULL;

-- Giảm trừ gia cảnh + trần BHTN + biểu thuế mới áp dụng từ kỳ thuế 2026
-- (NQ 110/2025/UBTVQH15; NĐ 293/2025/NĐ-CP; Luật Thuế TNCN 2025)
UPDATE salary_rules SET effective_to = DATE '2025-12-31'
WHERE effective_to IS NULL AND effective_from = DATE '2024-01-01' AND (
    (rule_type = 'DEDUCTION' AND rule_key IN ('SELF', 'DEPENDENT'))
    OR (rule_type = 'CALC' AND rule_key = 'BHTN_CAP')
    OR (rule_type = 'PIT_BRACKET' AND rule_key IN
        ('5000000', '10000000', '18000000', '32000000', '52000000', '80000000', '9999999999'))
);

INSERT INTO salary_rules (rule_type, rule_key, rule_value, unit, effective_from, description)
VALUES
    ('CALC', 'INSURANCE_CAP', 50600000, 'VND', '2026-07-01', 'Trần lương đóng BHXH, BHYT (20 x 2.530.000)'),
    -- Trần BHTN từng vùng = 20 lần lương tối thiểu vùng (tính trong code từ MIN_WAGE_*).
    -- Dòng BHTN_CAP cũ chỉ còn giá trị lịch sử (không đọc nữa), không seed dòng mới.
    -- Lương tối thiểu vùng (VND/tháng): NĐ 74/2024 từ 01/07/2024, NĐ 293/2025 từ 01/01/2026.
    ('CALC', 'MIN_WAGE_VUNG_I', 4960000, 'VND', '2024-07-01', 'Lương tối thiểu vùng I (NĐ 74/2024)'),
    ('CALC', 'MIN_WAGE_VUNG_II', 4410000, 'VND', '2024-07-01', 'Lương tối thiểu vùng II (NĐ 74/2024)'),
    ('CALC', 'MIN_WAGE_VUNG_III', 3860000, 'VND', '2024-07-01', 'Lương tối thiểu vùng III (NĐ 74/2024)'),
    ('CALC', 'MIN_WAGE_VUNG_IV', 3450000, 'VND', '2024-07-01', 'Lương tối thiểu vùng IV (NĐ 74/2024)'),
    ('CALC', 'MIN_WAGE_VUNG_I', 5310000, 'VND', '2026-01-01', 'Lương tối thiểu vùng I (NĐ 293/2025)'),
    ('CALC', 'MIN_WAGE_VUNG_II', 4730000, 'VND', '2026-01-01', 'Lương tối thiểu vùng II (NĐ 293/2025)'),
    ('CALC', 'MIN_WAGE_VUNG_III', 4140000, 'VND', '2026-01-01', 'Lương tối thiểu vùng III (NĐ 293/2025)'),
    ('CALC', 'MIN_WAGE_VUNG_IV', 3700000, 'VND', '2026-01-01', 'Lương tối thiểu vùng IV (NĐ 293/2025)'),
    ('DEDUCTION', 'SELF', 15500000, 'VND', '2026-01-01', 'Giảm trừ bản thân từ kỳ thuế 2026'),
    ('DEDUCTION', 'DEPENDENT', 6200000, 'VND', '2026-01-01', 'Giảm trừ mỗi người phụ thuộc từ kỳ thuế 2026'),
    ('PIT_BRACKET', '10000000', 5, 'PERCENT', '2026-01-01', 'Bậc 1: đến 10tr'),
    ('PIT_BRACKET', '30000000', 10, 'PERCENT', '2026-01-01', 'Bậc 2: trên 10-30tr'),
    ('PIT_BRACKET', '60000000', 20, 'PERCENT', '2026-01-01', 'Bậc 3: trên 30-60tr'),
    ('PIT_BRACKET', '100000000', 30, 'PERCENT', '2026-01-01', 'Bậc 4: trên 60-100tr'),
    ('PIT_BRACKET', '9999999999', 35, 'PERCENT', '2026-01-01', 'Bậc 5: trên 100tr'),
    -- Trần giờ làm thêm (BLLĐ Đ107): 40 giờ/tháng, 200 giờ/năm
    ('CALC', 'OT_MONTH_CAP', 40, 'HOURS', '2024-01-01', 'Trần giờ làm thêm trong tháng'),
    ('CALC', 'OT_YEAR_CAP', 200, 'HOURS', '2024-01-01', 'Trần giờ làm thêm trong năm'),
    -- Khấu trừ vãng lai (không HĐ/HĐ dưới 3 tháng): 2tr/lần trước 2026, 5tr/lần từ 2026 (NĐ 253)
    ('CALC', 'VANG_LAI_THRESHOLD', 2000000, 'VND', '2024-01-01', 'Ngưỡng khấu trừ vãng lai 10%/lần (trước 2026)'),
    ('CALC', 'VANG_LAI_THRESHOLD', 5000000, 'VND', '2026-01-01', 'Ngưỡng khấu trừ vãng lai 10%/lần (từ 2026)'),
    ('CALC', 'VANG_LAI_RATE', 10, 'PERCENT', '2024-01-01', 'Thuế suất khấu trừ vãng lai'),
    -- Cá nhân không cư trú: 20% trên toàn bộ thu nhập từ lương (không giảm trừ)
    ('CALC', 'NON_RESIDENT_RATE', 20, 'PERCENT', '2024-01-01', 'Thuế suất lương của cá nhân không cư trú'),
    -- Ngày công chuẩn quy ra giờ (1 công = 8 giờ) để tính lương giờ/ngày
    ('CALC', 'HOURS_PER_DAY', 8, 'HOURS', '2024-01-01', 'Số giờ của 1 ngày công chuẩn'),
    -- Lương tối thiểu giờ (VND/giờ): NĐ 74/2024 từ 01/07/2024, NĐ 293/2025 từ 01/01/2026
    ('CALC', 'MIN_WAGE_HOUR_VUNG_I', 23800, 'VND', '2024-07-01', 'Lương tối thiểu giờ vùng I (NĐ 74/2024)'),
    ('CALC', 'MIN_WAGE_HOUR_VUNG_II', 21200, 'VND', '2024-07-01', 'Lương tối thiểu giờ vùng II (NĐ 74/2024)'),
    ('CALC', 'MIN_WAGE_HOUR_VUNG_III', 18600, 'VND', '2024-07-01', 'Lương tối thiểu giờ vùng III (NĐ 74/2024)'),
    ('CALC', 'MIN_WAGE_HOUR_VUNG_IV', 16600, 'VND', '2024-07-01', 'Lương tối thiểu giờ vùng IV (NĐ 74/2024)'),
    ('CALC', 'MIN_WAGE_HOUR_VUNG_I', 25500, 'VND', '2026-01-01', 'Lương tối thiểu giờ vùng I (NĐ 293/2025)'),
    ('CALC', 'MIN_WAGE_HOUR_VUNG_II', 22700, 'VND', '2026-01-01', 'Lương tối thiểu giờ vùng II (NĐ 293/2025)'),
    ('CALC', 'MIN_WAGE_HOUR_VUNG_III', 20000, 'VND', '2026-01-01', 'Lương tối thiểu giờ vùng III (NĐ 293/2025)'),
    ('CALC', 'MIN_WAGE_HOUR_VUNG_IV', 17800, 'VND', '2026-01-01', 'Lương tối thiểu giờ vùng IV (NĐ 293/2025)')
ON CONFLICT (rule_type, rule_key, effective_from) DO NOTHING;

-- Miễn thuế TNCN tiền ăn giữa ca, ăn trưa (NĐ 253 Đ8 khoản 2):
-- tối đa 730.000đ/tháng trước 01/07/2026, 1.200.000đ/tháng từ 01/07/2026
INSERT INTO salary_rules (rule_type, rule_key, rule_value, unit, effective_from, effective_to, description)
VALUES
    ('ALLOWANCE', 'LUNCH_EXEMPT_CAP', 730000, 'VND', '2024-01-01', DATE '2026-06-30', 'Trần ăn giữa ca miễn thuế (trước 07/2026)'),
    ('ALLOWANCE', 'LUNCH_EXEMPT_CAP', 1200000, 'VND', '2026-07-01', NULL, 'Trần ăn giữa ca miễn thuế (từ 07/2026)')
ON CONFLICT (rule_type, rule_key, effective_from) DO NOTHING;

-- =====================================================================
-- UC19 Lương lễ/Tết (BLLĐ 2019 Đ112 nghỉ hưởng nguyên lương, Đ98 làm lễ 300%):
-- lịch lễ + cột lương lễ trên payrolls (ADD COLUMN IF NOT EXISTS: chạy lại an toàn)
-- =====================================================================

CREATE TABLE IF NOT EXISTS public_holidays (
    holiday_date DATE PRIMARY KEY,
    name         VARCHAR(200) NOT NULL
);

ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS holiday_amount DECIMAL(15, 2) NOT NULL DEFAULT 0;
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS weekend_amount DECIMAL(15, 2) NOT NULL DEFAULT 0;
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS night_amount DECIMAL(15, 2) NOT NULL DEFAULT 0;

-- Giờ làm đêm trên bảng chấm công (khung 22h–6h): giờ thường + giờ OT đêm (tập con của giờ OT)
ALTER TABLE attendances ADD COLUMN IF NOT EXISTS night_hours DECIMAL(5, 2) NOT NULL DEFAULT 0;
ALTER TABLE attendances ADD COLUMN IF NOT EXISTS night_ot_hours DECIMAL(5, 2) NOT NULL DEFAULT 0;

-- Hệ số làm việc ngày lễ/Tết (người hưởng lương tháng: +300% ngoài lương tháng)
INSERT INTO salary_rules (rule_type, rule_key, rule_value, unit, effective_from, description)
VALUES
    ('OT', 'HOLIDAY_MULTIPLIER', 3, 'MULTIPLIER', '2024-01-01', 'Hệ số làm việc ngày lễ, Tết'),
    ('OT', 'WEEKEND_MULTIPLIER', 2, 'MULTIPLIER', '2024-01-01', 'Hệ số làm việc ngày nghỉ hằng tuần'),
    ('OT', 'NIGHT_MULTIPLIER', 0.3, 'MULTIPLIER', '2024-01-01', 'Phụ trội làm việc ban đêm 22h-6h (BLLĐ Đ98)'),
    ('OT', 'NIGHT_OT_EXTRA', 0.2, 'MULTIPLIER', '2024-01-01', 'Phụ trội thêm khi tăng ca vào ban đêm (BLLĐ Đ98)')
ON CONFLICT (rule_type, rule_key, effective_from) DO NOTHING;

-- Lịch lễ 2026 (11 ngày theo Đ112 + 1 ngày nghỉ bù Giỗ Tổ 27/04):
-- Tết Âm lịch 16-20/02, Giỗ Tổ 26/04 (CN, nghỉ bù 27/04), 30/04-01/05, Quốc khánh 01-02/09
INSERT INTO public_holidays (holiday_date, name)
VALUES
    (DATE '2026-01-01', 'Tết Dương lịch'),
    (DATE '2026-02-16', 'Tết Âm lịch (29 Tết)'),
    (DATE '2026-02-17', 'Tết Âm lịch (mùng 1)'),
    (DATE '2026-02-18', 'Tết Âm lịch (mùng 2)'),
    (DATE '2026-02-19', 'Tết Âm lịch (mùng 3)'),
    (DATE '2026-02-20', 'Tết Âm lịch (mùng 4)'),
    (DATE '2026-04-26', 'Giỗ Tổ Hùng Vương (10/3 âm lịch)'),
    (DATE '2026-04-27', 'Nghỉ bù Giỗ Tổ Hùng Vương'),
    (DATE '2026-04-30', 'Ngày Chiến thắng'),
    (DATE '2026-05-01', 'Ngày Quốc tế Lao động'),
    (DATE '2026-09-01', 'Nghỉ Quốc khánh (ngày liền kề)'),
    (DATE '2026-09-02', 'Ngày Quốc khánh')
ON CONFLICT (holiday_date) DO NOTHING;

-- =====================================================================
-- Vòng SME đối chiếu: khoán/doanh thu, ngừng việc, tạm ứng/thưởng,
-- công chuẩn động, ngày nghỉ tuần cấu hình, thử việc theo trình độ
-- =====================================================================

-- Hồ sơ mới: trình độ + quản lý (Đ25), đặc thù 300h OT/năm, hoa hồng/chỉ tiêu (REVENUE)
ALTER TABLE employees ADD COLUMN IF NOT EXISTS education_level VARCHAR(20) DEFAULT 'OTHER';
ALTER TABLE employees ADD COLUMN IF NOT EXISTS is_manager BOOLEAN NOT NULL DEFAULT false;
ALTER TABLE employees ADD COLUMN IF NOT EXISTS special_ot BOOLEAN NOT NULL DEFAULT false;
ALTER TABLE employees ADD COLUMN IF NOT EXISTS commission_rate DECIMAL(5, 2);
ALTER TABLE employees ADD COLUMN IF NOT EXISTS revenue_target DECIMAL(15, 2);
-- Phụ cấp phải đóng BHXH riêng từng người (ghi trong HĐLĐ — QĐ 595)
ALTER TABLE employees ADD COLUMN IF NOT EXISTS insurable_allowance DECIMAL(15, 2);

-- Dòng lương mới: ngừng việc (Đ99), thưởng, tạm ứng, % khoán, thời điểm chi trả
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS stoppage_amount DECIMAL(15, 2) NOT NULL DEFAULT 0;
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS bonus_amount DECIMAL(15, 2) NOT NULL DEFAULT 0;
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS advance_amount DECIMAL(15, 2) NOT NULL DEFAULT 0;
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS contract_completion DECIMAL(5, 2) NOT NULL DEFAULT 100;
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS paid_at TIMESTAMP;
-- Trong đó BHTN đã đóng trong kỳ (để trừ khi tính trợ cấp thôi/mất việc Đ46–Đ47)
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS bhtn_amount DECIMAL(15, 2) NOT NULL DEFAULT 0;

-- Lịch sử đóng BHTN ngoài hệ thống (các tháng trước khi dùng phần mềm — Đ8 NĐ 145/2020)
CREATE TABLE IF NOT EXISTS bhtn_history (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id     BIGINT NOT NULL REFERENCES employees (id),
    period          VARCHAR(7) NOT NULL CONSTRAINT ck_bhtn_period_format CHECK (period ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'),
    amount          DECIMAL(15, 2) NOT NULL CONSTRAINT ck_bhtn_amount CHECK (amount >= 0),
    note            VARCHAR(500),
    created_at      TIMESTAMP NOT NULL DEFAULT now(),
    CONSTRAINT uq_bhtn_employee_period UNIQUE (employee_id, period)
);
CREATE INDEX IF NOT EXISTS ix_bhtn_employee_period
    ON bhtn_history (employee_id, period);

-- Sổ chi trợ cấp thôi/mất việc (lần sau trừ thời gian đã hưởng — Đ46–Đ47)
CREATE TABLE IF NOT EXISTS severance_payments (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id     BIGINT NOT NULL REFERENCES employees (id),
    benefit_type    VARCHAR(20) NOT NULL DEFAULT 'SEVERANCE'
        CONSTRAINT ck_sev_type CHECK (benefit_type IN ('SEVERANCE', 'JOB_LOSS')),
    paid_date       DATE NOT NULL,
    covered_months  INTEGER NOT NULL CONSTRAINT ck_sev_months CHECK (covered_months >= 0),
    amount          DECIMAL(15, 2) NOT NULL CONSTRAINT ck_sev_amount CHECK (amount >= 0),
    note            VARCHAR(500),
    created_at      TIMESTAMP NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_sev_employee_paid
    ON severance_payments (employee_id, paid_date);

-- Dòng lương mới: ngừng việc (Đ99), thưởng, tạm ứng, % khoán, thời điểm chi trả
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS stoppage_amount DECIMAL(15, 2) NOT NULL DEFAULT 0;
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS bonus_amount DECIMAL(15, 2) NOT NULL DEFAULT 0;
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS advance_amount DECIMAL(15, 2) NOT NULL DEFAULT 0;
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS contract_completion DECIMAL(5, 2) NOT NULL DEFAULT 100;
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS paid_at TIMESTAMP;

-- Trạng thái ngừng việc trên bảng công (DB cũ chỉ có 4 trạng thái nên nới CHECK)
ALTER TABLE attendances DROP CONSTRAINT IF EXISTS ck_att_status;
ALTER TABLE attendances ADD CONSTRAINT ck_att_status
    CHECK (status IN ('PRESENT', 'ABSENT', 'LEAVE', 'HOLIDAY', 'STOPPAGE'));

-- Doanh số ngày của NV hưởng lương doanh thu (1 NV 1 dòng/ngày, ghi đè)
CREATE TABLE IF NOT EXISTS revenue_records (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id     BIGINT NOT NULL REFERENCES employees (id),
    work_date       DATE NOT NULL,
    amount          DECIMAL(15, 2) NOT NULL DEFAULT 0 CONSTRAINT ck_rev_amount CHECK (amount >= 0),
    created_at      TIMESTAMP NOT NULL DEFAULT now(),
    updated_at      TIMESTAMP NOT NULL DEFAULT now(),
    CONSTRAINT uq_revenue_employee_date UNIQUE (employee_id, work_date)
);
CREATE INDEX IF NOT EXISTS ix_revenue_employee_date
    ON revenue_records (employee_id, work_date);

-- Tạm ứng lương trong kỳ (quyết toán trừ vào thực nhận cùng kỳ)
CREATE TABLE IF NOT EXISTS employee_advances (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id     BIGINT NOT NULL REFERENCES employees (id),
    period          VARCHAR(7) NOT NULL CONSTRAINT ck_adv_period_format CHECK (period ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'),
    amount          DECIMAL(15, 2) NOT NULL CONSTRAINT ck_adv_amount CHECK (amount >= 0),
    note            VARCHAR(500),
    created_at      TIMESTAMP NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_advances_employee_period
    ON employee_advances (employee_id, period);

-- Thưởng kỳ: tháng 13, Tết, lễ, hiệu quả (chịu thuế, không đóng BHXH)
CREATE TABLE IF NOT EXISTS bonuses (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id     BIGINT NOT NULL REFERENCES employees (id),
    period          VARCHAR(7) NOT NULL CONSTRAINT ck_bonus_period_format CHECK (period ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'),
    bonus_type      VARCHAR(20) NOT NULL DEFAULT 'OTHER'
        CONSTRAINT ck_bonus_type CHECK (bonus_type IN ('MONTH13', 'TET', 'HOLIDAY', 'PERFORMANCE', 'OTHER')),
    amount          DECIMAL(15, 2) NOT NULL CONSTRAINT ck_bonus_amount CHECK (amount >= 0),
    note            VARCHAR(500),
    created_at      TIMESTAMP NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_bonuses_employee_period
    ON bonuses (employee_id, period);

-- Quy tắc mới: ngày nghỉ tuần (7 = Chủ nhật), trần OT đặc thù 300h/năm,
-- ngày trả lương tháng sau, lãi chậm %/năm
INSERT INTO salary_rules (rule_type, rule_key, rule_value, unit, effective_from, description)
VALUES
    ('CALC', 'WEEKLY_REST_DAY', 7, 'DAY', '2024-01-01', 'Ngày nghỉ hằng tuần (1-7 ISO, 7 = Chủ nhật — Đ111)'),
    ('CALC', 'OT_YEAR_CAP_SPECIAL', 300, 'HOURS', '2024-01-01', 'Trần OT năm ngành đặc thù'),
    ('CALC', 'PAYMENT_DAY', 5, 'DAY', '2024-01-01', 'Ngày trả lương của tháng sau'),
    ('CALC', 'LATE_ANNUAL_RATE', 4, 'PERCENT', '2024-01-01', 'Lãi chậm trả lương %/năm')
ON CONFLICT (rule_type, rule_key, effective_from) DO NOTHING;

-- ============================ MISA BATCH ============================
-- Lượt tính lương trong kỳ (tạm ứng + chính thức), KPI, khoản tùy chỉnh,
-- BH người sử dụng lao động, lương hệ số

-- Lượt tính: tạm ứng (ADVANCE) hay chính thức (OFFICIAL)
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS run_type VARCHAR(20) NOT NULL DEFAULT 'OFFICIAL';
ALTER TABLE payrolls DROP CONSTRAINT IF EXISTS uq_payrolls_employee_period;
ALTER TABLE payrolls DROP CONSTRAINT IF EXISTS uq_payrolls_employee_period_run;
ALTER TABLE payrolls ADD CONSTRAINT uq_payrolls_employee_period_run
    UNIQUE (employee_id, period, run_type);
-- Ràng buộc miền giá trị (app đã chặn, DB chặn thêm cho dữ liệu sửa tay)
ALTER TABLE payrolls DROP CONSTRAINT IF EXISTS ck_payrolls_run_type;
ALTER TABLE payrolls ADD CONSTRAINT ck_payrolls_run_type
    CHECK (run_type IN ('ADVANCE', 'OFFICIAL'));
ALTER TABLE payrolls DROP CONSTRAINT IF EXISTS ck_payrolls_completion;
ALTER TABLE payrolls ADD CONSTRAINT ck_payrolls_completion
    CHECK (contract_completion IS NULL
        OR (contract_completion >= 0 AND contract_completion <= 100));

-- Khoản mới trên dòng lương: KPI, tùy chỉnh, BH người sử dụng lao động
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS kpi_amount DECIMAL(15, 2) NOT NULL DEFAULT 0;
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS custom_amount DECIMAL(15, 2) NOT NULL DEFAULT 0;
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS custom_insurable DECIMAL(15, 2) NOT NULL DEFAULT 0;
ALTER TABLE payrolls ADD COLUMN IF NOT EXISTS employer_insurance DECIMAL(15, 2) NOT NULL DEFAULT 0;

-- Hệ số lương + mốc tính (lương cơ sở / tối thiểu vùng) trên hồ sơ NV
ALTER TABLE employees ADD COLUMN IF NOT EXISTS salary_coefficient DECIMAL(8, 3);
ALTER TABLE employees ADD COLUMN IF NOT EXISTS coefficient_base VARCHAR(20);
ALTER TABLE employees DROP CONSTRAINT IF EXISTS ck_employees_coefficient;
ALTER TABLE employees ADD CONSTRAINT ck_employees_coefficient
    CHECK (salary_coefficient IS NULL OR salary_coefficient > 0);
ALTER TABLE employees DROP CONSTRAINT IF EXISTS ck_employees_coefficient_base;
ALTER TABLE employees ADD CONSTRAINT ck_employees_coefficient_base
    CHECK (coefficient_base IS NULL
        OR coefficient_base IN ('STATE_BASE', 'REGION_MIN'));

-- Điểm KPI theo nhân viên-tháng (1 NV 1 dòng/kỳ, ghi đè)
CREATE TABLE IF NOT EXISTS kpi_records (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id     BIGINT NOT NULL REFERENCES employees (id),
    period          VARCHAR(7) NOT NULL CONSTRAINT ck_kpi_period_format CHECK (period ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'),
    score           DECIMAL(5, 2) NOT NULL CONSTRAINT ck_kpi_score CHECK (score >= 0 AND score <= 100),
    amount          DECIMAL(15, 2) CONSTRAINT ck_kpi_amount CHECK (amount IS NULL OR amount >= 0),
    note            VARCHAR(500),
    created_at      TIMESTAMP NOT NULL DEFAULT now(),
    CONSTRAINT uq_kpi_employee_period UNIQUE (employee_id, period)
);
CREATE INDEX IF NOT EXISTS ix_kpi_employee_period
    ON kpi_records (employee_id, period);

-- Tỉ lệ phân bổ chi phí lương của phòng cho từng đối tượng (tổng mỗi phòng ≤ 100%)
CREATE TABLE IF NOT EXISTS cost_allocations (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    department      VARCHAR(100) NOT NULL,
    cost_object     VARCHAR(100) NOT NULL,
    percent         DECIMAL(5, 2) NOT NULL CONSTRAINT ck_alloc_percent CHECK (percent > 0 AND percent <= 100),
    note            VARCHAR(500),
    created_at      TIMESTAMP NOT NULL DEFAULT now(),
    CONSTRAINT uq_alloc_dept_object UNIQUE (department, cost_object)
);

-- Phiếu chi trả lương (chi nhiều lần trong kỳ, không vượt số còn phải trả).
-- method gồm TRANSFER dùng chung với enum thanh toán hóa đơn (khỏi vỡ CHECK).
CREATE TABLE IF NOT EXISTS payment_vouchers (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    period          VARCHAR(7) NOT NULL CONSTRAINT ck_voucher_period_format CHECK (period ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'),
    amount          DECIMAL(15, 2) NOT NULL CONSTRAINT ck_voucher_amount CHECK (amount > 0),
    method          VARCHAR(20) NOT NULL DEFAULT 'BANK_TRANSFER'
        CONSTRAINT ck_voucher_method CHECK (method IN ('CASH', 'TRANSFER', 'BANK_TRANSFER')),
    paid_date       DATE NOT NULL DEFAULT CURRENT_DATE,
    note            VARCHAR(500),
    created_at      TIMESTAMP NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_vouchers_period
    ON payment_vouchers (period);
ALTER TABLE payment_vouchers DROP CONSTRAINT IF EXISTS ck_voucher_method;
ALTER TABLE payment_vouchers ADD CONSTRAINT ck_voucher_method
    CHECK (method IN ('CASH', 'TRANSFER', 'BANK_TRANSFER'));

-- Mẫu bảng lương: bộ khoản tùy chỉnh dùng chung theo phòng / toàn công ty
CREATE TABLE IF NOT EXISTS salary_templates (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name            VARCHAR(200) NOT NULL UNIQUE,
    department      VARCHAR(100),
    active          BOOLEAN NOT NULL DEFAULT true,
    note            VARCHAR(500),
    created_at      TIMESTAMP NOT NULL DEFAULT now()
);

-- Khoản lương trong mẫu (mã duy nhất trong mẫu)
CREATE TABLE IF NOT EXISTS template_items (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    template_id     BIGINT NOT NULL REFERENCES salary_templates (id),
    code            VARCHAR(50) NOT NULL,
    name            VARCHAR(200) NOT NULL,
    default_amount  DECIMAL(15, 2) NOT NULL DEFAULT 0 CONSTRAINT ck_item_amount CHECK (default_amount >= 0),
    taxable         BOOLEAN NOT NULL DEFAULT true,
    insurable       BOOLEAN NOT NULL DEFAULT false,
    created_at      TIMESTAMP NOT NULL DEFAULT now(),
    CONSTRAINT uq_template_item_code UNIQUE (template_id, code)
);

-- Khoản tùy chỉnh của nhân viên trong kỳ (từ mẫu hoặc nhập tự do)
CREATE TABLE IF NOT EXISTS payroll_custom_items (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id     BIGINT NOT NULL REFERENCES employees (id),
    period          VARCHAR(7) NOT NULL CONSTRAINT ck_custom_period_format CHECK (period ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'),
    template_item_id BIGINT REFERENCES template_items (id),
    code            VARCHAR(50) NOT NULL,
    name            VARCHAR(200) NOT NULL,
    amount          DECIMAL(15, 2) NOT NULL CONSTRAINT ck_custom_amount CHECK (amount > 0),
    taxable         BOOLEAN NOT NULL DEFAULT true,
    insurable       BOOLEAN NOT NULL DEFAULT false,
    created_at      TIMESTAMP NOT NULL DEFAULT now(),
    CONSTRAINT uq_custom_employee_period_code UNIQUE (employee_id, period, code)
);
CREATE INDEX IF NOT EXISTS ix_custom_employee_period
    ON payroll_custom_items (employee_id, period);

-- Quy tắc mới: lương cơ sở (mốc hệ số), đơn giá điểm KPI, tỉ lệ BH người sử dụng lao động
INSERT INTO salary_rules (rule_type, rule_key, rule_value, unit, effective_from, description)
VALUES
    ('CALC', 'STATE_BASE_SALARY', 2340000, 'VND', '2024-01-01', 'Lương cơ sở (mốc tính lương hệ số)'),
    ('CALC', 'STATE_BASE_SALARY', 2530000, 'VND', '2026-07-01', 'Lương cơ sở từ 07/2026'),
    ('CALC', 'KPI_UNIT', 0, 'VND', '2024-01-01', 'Đơn giá 1 điểm KPI (0 = chưa áp dụng)'),
    ('INSURANCE', 'BHXH_ER', 14, 'PERCENT', '2024-01-01', 'BHXH hưu trí-tử tuất NSDLĐ đóng'),
    ('INSURANCE', 'BHXH_OS_ER', 3, 'PERCENT', '2024-01-01', 'BHXH ốm đau-thai sản NSDLĐ đóng'),
    ('INSURANCE', 'BHYT_ER', 3, 'PERCENT', '2024-01-01', 'BHYT người sử dụng lao động đóng'),
    ('INSURANCE', 'TNLD_ER', 0.5, 'PERCENT', '2024-01-01', 'TNLĐ-BNN NSDLĐ đóng (0,3% nếu đủ ĐK NĐ 58)'),
    ('INSURANCE', 'BHTN_ER', 1, 'PERCENT', '2024-01-01', 'BHTN người sử dụng lao động đóng')
ON CONFLICT (rule_type, rule_key, effective_from) DO NOTHING;
