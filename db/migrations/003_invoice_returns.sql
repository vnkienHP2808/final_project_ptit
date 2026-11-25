-- Add sales-return references to an existing ERP database. Transactional and safe to run again.
-- Fresh databases get these columns from db/init.sql; this file is for volumes created before 12/11/2026.
BEGIN;

ALTER TABLE invoices ADD COLUMN IF NOT EXISTS original_invoice_id BIGINT REFERENCES invoices (id);
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS return_reason VARCHAR(500);
CREATE INDEX IF NOT EXISTS ix_invoices_original_invoice ON invoices (original_invoice_id);

ALTER TABLE invoice_items ADD COLUMN IF NOT EXISTS original_invoice_item_id BIGINT REFERENCES invoice_items (id);
CREATE INDEX IF NOT EXISTS ix_invoice_items_original_item ON invoice_items (original_invoice_item_id);

COMMIT;
