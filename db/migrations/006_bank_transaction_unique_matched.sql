-- Bảo đảm mỗi hóa đơn chỉ có tối đa 1 giao dịch ngân hàng MATCHED.
-- Trước khi chạy migration, kiểm tra dữ liệu trùng hiện có:
--   SELECT matched_invoice_id, COUNT(*)
--   FROM bank_transactions
--   WHERE status = 'MATCHED' AND matched_invoice_id IS NOT NULL
--   GROUP BY matched_invoice_id
--   HAVING COUNT(*) > 1;
BEGIN;

CREATE UNIQUE INDEX IF NOT EXISTS ux_bank_transactions_matched_invoice
    ON bank_transactions (matched_invoice_id)
    WHERE status = 'MATCHED' AND matched_invoice_id IS NOT NULL;

COMMIT;
