-- Thêm giá vốn lịch sử cho từng dòng hóa đơn (snapshot lúc bán/trả).
-- Cần cho COGS và cho việc tính lại bình quân gia quyền toàn hệ thống khi trả hàng.
-- Transactional and safe to run again. Fresh databases get the column from db/init.sql.
BEGIN;

ALTER TABLE invoice_items ADD COLUMN IF NOT EXISTS unit_cost DECIMAL(15, 2);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'ck_ii_unit_cost'
    ) THEN
        ALTER TABLE invoice_items
            ADD CONSTRAINT ck_ii_unit_cost CHECK (unit_cost >= 0);
    END IF;
END $$;

-- Dữ liệu cũ chưa lưu giá vốn: tạm lấy giá vốn hiện tại của biến thể.
UPDATE invoice_items ii
SET unit_cost = pv.cost_price
FROM product_variants pv
WHERE pv.id = ii.variant_id
  AND ii.unit_cost IS NULL;

COMMIT;
