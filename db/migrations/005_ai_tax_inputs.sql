-- AI inputs for period tax figures (AI spec 2026-11-16-period-tax-calculation §3).
-- Payroll reaches the AI only as monthly totals: no name, no individual amount. The payrolls,
-- employees, users, customers and attendances tables are never granted to ai_reader.
-- Supplier payments are business records, read to check the non-cash payment condition for input VAT.
-- Idempotent: run after 002_ai_inputs.sql, and again after ai_reader is provisioned. Numbered 005 to follow the
-- platform's 003_invoice_returns.sql and 004_invoice_item_cost.sql (branch feat/return-item).
BEGIN;

CREATE OR REPLACE VIEW ai_payroll_monthly AS
SELECT period,
       status,
       count(*)                 AS employees,
       sum(total_income)        AS total_income,
       sum(insurance_deduction) AS insurance_deduction,
       sum(taxable_income)      AS taxable_income,
       sum(pit_amount)          AS pit_amount,
       sum(insurance_base)      AS insurance_base  -- salary insurance is paid on; the employer's rates are not in ERP
FROM payrolls
GROUP BY period, status;

COMMENT ON VIEW ai_payroll_monthly IS
    'Monthly payroll totals per status for the AI service; no per-employee data.';

DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='ai_reader') THEN
        GRANT SELECT ON ai_payroll_monthly, supplier_payments, supplier_payment_allocations TO ai_reader;
    END IF;
END $$;

COMMIT;
