-- Add AI inputs to an existing ERP database. Transactional and safe to run again.
-- No existing products, tax categories, invoices or chat history are deleted.
BEGIN;

ALTER TABLE company_info ADD COLUMN IF NOT EXISTS business_type VARCHAR(30) NOT NULL DEFAULT 'UNKNOWN';
ALTER TABLE company_info ADD COLUMN IF NOT EXISTS vat_method VARCHAR(20) NOT NULL DEFAULT 'UNKNOWN';
ALTER TABLE company_info ADD COLUMN IF NOT EXISTS main_industry VARCHAR(255);

ALTER TABLE tax_categories ADD COLUMN IF NOT EXISTS code VARCHAR(40);
ALTER TABLE tax_categories ADD COLUMN IF NOT EXISTS tax_type VARCHAR(20) NOT NULL DEFAULT 'VAT';
ALTER TABLE tax_categories ADD COLUMN IF NOT EXISTS treatment VARCHAR(30) NOT NULL DEFAULT 'UNCLASSIFIED';
ALTER TABLE tax_categories ADD COLUMN IF NOT EXISTS effective_from DATE;
ALTER TABLE tax_categories ADD COLUMN IF NOT EXISTS effective_to DATE;
ALTER TABLE tax_categories ADD COLUMN IF NOT EXISTS legal_basis VARCHAR(255);
-- A 0 rate does not tell us whether a legacy row is VAT0, exempt or not declarable.
-- Preserve that uncertainty until the accountant classifies the row.
UPDATE tax_categories SET code = 'LEGACY_' || id WHERE code IS NULL;
ALTER TABLE tax_categories ALTER COLUMN code SET NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_tax_categories_code ON tax_categories (code);

-- ERP tạo danh mục thuế mà không gửi code (entity không map cột này), nên phải có
-- default sinh mã để INSERT không vi phạm NOT NULL. Sequence được đẩy vượt các mã
-- TAX_n đã tồn tại để chạy lại migration không sinh trùng.
CREATE SEQUENCE IF NOT EXISTS tax_categories_code_seq;
ALTER TABLE tax_categories
    ALTER COLUMN code SET DEFAULT 'TAX_' || nextval('tax_categories_code_seq');
DO $$
DECLARE max_n INTEGER;
BEGIN
    SELECT COALESCE(MAX(substring(code FROM '^TAX_([0-9]+)$')::INTEGER), 0)
      INTO max_n
      FROM tax_categories;
    PERFORM setval('tax_categories_code_seq', GREATEST(max_n, 1), max_n > 0);
END $$;

ALTER TABLE suppliers ADD COLUMN IF NOT EXISTS lead_time_days INTEGER;

CREATE TABLE IF NOT EXISTS categories (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    tax_category_id BIGINT REFERENCES tax_categories(id),
    description TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT now(),
    updated_at TIMESTAMP NOT NULL DEFAULT now()
);
ALTER TABLE products ADD COLUMN IF NOT EXISTS description TEXT;
ALTER TABLE products ADD COLUMN IF NOT EXISTS category_id BIGINT REFERENCES categories(id);
-- Older ERP databases keep a free-text products.category column: carry it into categories.
-- Newer ones (init.sql v3.1+) already have category_id only, so the block is skipped.
DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.columns
               WHERE table_schema = current_schema() AND table_name = 'products' AND column_name = 'category') THEN
        INSERT INTO categories(name)
        SELECT DISTINCT btrim(category) FROM products
        WHERE NULLIF(btrim(category), '') IS NOT NULL
        ON CONFLICT(name) DO NOTHING;
        UPDATE products p SET category_id = c.id FROM categories c
        WHERE p.category_id IS NULL AND c.name = btrim(p.category);
    END IF;
END $$;

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid='company_info'::regclass AND conname='ck_company_business_type') THEN
        ALTER TABLE company_info ADD CONSTRAINT ck_company_business_type
            CHECK (business_type IN ('UNKNOWN', 'COMPANY', 'HOUSEHOLD', 'SOLE_PROPRIETOR'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid='company_info'::regclass AND conname='ck_company_vat_method') THEN
        ALTER TABLE company_info ADD CONSTRAINT ck_company_vat_method CHECK (vat_method IN ('UNKNOWN', 'DEDUCTION', 'DIRECT'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid='tax_categories'::regclass AND conname='ck_tax_categories_treatment') THEN
        ALTER TABLE tax_categories ADD CONSTRAINT ck_tax_categories_treatment
            CHECK (treatment IN ('UNCLASSIFIED', 'TAXABLE', 'ZERO_RATED', 'EXEMPT', 'NOT_DECLARABLE'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid='tax_categories'::regclass AND conname='ck_tax_categories_dates') THEN
        ALTER TABLE tax_categories ADD CONSTRAINT ck_tax_categories_dates
            CHECK (effective_to IS NULL OR effective_from IS NULL OR effective_to > effective_from);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid='suppliers'::regclass AND conname='ck_suppliers_lead_time') THEN
        ALTER TABLE suppliers ADD CONSTRAINT ck_suppliers_lead_time CHECK (lead_time_days IS NULL OR lead_time_days >= 0);
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS ix_products_category_id ON products(category_id);
CREATE INDEX IF NOT EXISTS ix_variants_product_id ON product_variants(product_id);
CREATE INDEX IF NOT EXISTS ix_invoice_items_variant_invoice ON invoice_items(variant_id, invoice_id);
CREATE INDEX IF NOT EXISTS ix_purchase_items_variant_order ON purchase_order_items(variant_id, purchase_order_id);
CREATE INDEX IF NOT EXISTS ix_invoices_status_type_created ON invoices(status, type, created_at);
CREATE INDEX IF NOT EXISTS ix_purchase_orders_status_created ON purchase_orders(status, created_at);

INSERT INTO roles(name, code, description)
VALUES ('Người duyệt câu trả lời thuế', 'TAX_REVIEWER', 'Duyệt câu trả lời AI có căn cứ pháp lý')
ON CONFLICT(code) DO NOTHING;

-- Do not create credentials in a migration. Provision ai_reader separately, then rerun this file.
DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='ai_reader') THEN
        EXECUTE format('GRANT CONNECT ON DATABASE %I TO ai_reader', current_database());
        GRANT USAGE ON SCHEMA public TO ai_reader;
        GRANT SELECT ON company_info, products, product_variants, categories, tax_categories,
            suppliers, warehouses, invoices, invoice_items, stock_movements,
            purchase_orders, purchase_order_items TO ai_reader;
    END IF;
END $$;

COMMIT;
