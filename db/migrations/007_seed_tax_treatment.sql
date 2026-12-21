-- Demo seed only: classify the VAT categories of db/seed.sql so the AI tax scan (Luồng 2) can check products.
-- 002_ai_inputs.sql leaves legacy rows UNCLASSIFIED until an accountant decides, because a 0 rate alone does not say
-- VAT 0%, exempt or not declarable. The seed rows say it in their own name and description (VAT 0% is exports,
-- KCT is not subject to VAT), so they are classified here. Only rows with exactly the seed name and rate that are
-- still UNCLASSIFIED change: categories an accountant created or already classified are left alone.
-- Idempotent; run after 002. Numbered 007 after the platform's 006_bank_transaction_unique_matched.sql.
BEGIN;

UPDATE tax_categories t
SET treatment = s.treatment
FROM (VALUES ('VAT 0%', 0.00, 'ZERO_RATED'),
             ('VAT 5%', 5.00, 'TAXABLE'),
             ('VAT 8%', 8.00, 'TAXABLE'),
             ('VAT 10%', 10.00, 'TAXABLE'),
             ('KCT - Không chịu thuế GTGT', 0.00, 'EXEMPT')) AS s(name, rate, treatment)
WHERE t.name = s.name AND t.rate = s.rate AND t.tax_type = 'VAT' AND t.treatment = 'UNCLASSIFIED';

COMMIT;
