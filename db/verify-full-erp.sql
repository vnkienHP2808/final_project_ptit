-- Every row must return failures = 0. Checks are scoped to this demo dataset.
WITH checks AS (
 SELECT 'invoice_line_arithmetic' AS check_name,count(*) AS failures
 FROM invoice_items l JOIN invoices i ON i.id=l.invoice_id WHERE i.code ~ '^DM-(HD|TH)-' AND
 (l.discount_amount<>round(l.quantity*l.unit_price*l.discount_rate/100,2) OR
 l.tax_amount<>round((l.quantity*l.unit_price-l.discount_amount)*l.tax_rate/100,2) OR
 l.line_total<>l.quantity*l.unit_price-l.discount_amount+l.tax_amount)
 UNION ALL
 SELECT 'invoice_header_totals',count(*) FROM invoices i LEFT JOIN LATERAL
 (SELECT sum(quantity*unit_price) subtotal,sum(discount_amount) discount,sum(tax_amount) tax,sum(line_total) total
 FROM invoice_items WHERE invoice_id=i.id) l ON true WHERE i.code ~ '^DM-(HD|TH)-' AND
 (l.total IS NULL OR (i.subtotal,i.discount_amount,i.tax_amount,i.total_amount) IS DISTINCT FROM (l.subtotal,l.discount,l.tax,l.total))
 UNION ALL
 SELECT 'purchase_line_arithmetic',count(*) FROM purchase_order_items l JOIN purchase_orders p ON p.id=l.purchase_order_id
 WHERE p.code LIKE 'DM-PN-%' AND (l.tax_amount<>round(l.quantity*l.unit_cost*l.tax_rate/100,2) OR
 l.line_total<>l.quantity*l.unit_cost+l.tax_amount)
 UNION ALL
 SELECT 'purchase_header_totals',count(*) FROM purchase_orders p LEFT JOIN LATERAL
 (SELECT sum(quantity*unit_cost) subtotal,sum(tax_amount) tax,sum(line_total) total FROM purchase_order_items WHERE purchase_order_id=p.id) l ON true
 WHERE p.code LIKE 'DM-PN-%' AND (l.total IS NULL OR (p.subtotal,p.tax_amount,p.total_amount) IS DISTINCT FROM (l.subtotal,l.tax,l.total))
 UNION ALL
 SELECT 'purchase_payment_allocations',count(*) FROM purchase_orders p LEFT JOIN LATERAL
 (SELECT coalesce(sum(amount),0) paid FROM supplier_payment_allocations WHERE purchase_order_id=p.id) a ON true
 WHERE p.code LIKE 'DM-PN-%' AND (p.paid_amount<>a.paid OR p.paid_amount>p.total_amount OR
 p.payment_status<>CASE WHEN p.paid_amount=0 THEN 'UNPAID' WHEN p.paid_amount=p.total_amount THEN 'PAID' ELSE 'PARTIAL' END)
 UNION ALL
 SELECT 'supplier_payment_totals',count(*) FROM supplier_payments p LEFT JOIN LATERAL
 (SELECT coalesce(sum(a.amount),0) total,count(*) FILTER (WHERE po.supplier_id<>p.supplier_id) wrong_supplier
 FROM supplier_payment_allocations a JOIN purchase_orders po ON po.id=a.purchase_order_id WHERE a.payment_id=p.id) a ON true
 WHERE p.code LIKE 'DM-PC-%' AND p.kind='ORDER' AND (p.amount<>a.total OR a.wrong_supplier>0)
 UNION ALL
 SELECT 'completed_invoice_stock',count(*) FROM invoice_items l JOIN invoices i ON i.id=l.invoice_id LEFT JOIN LATERAL
 (SELECT sum(quantity) qty,count(*) n FROM stock_movements WHERE reference_type='INVOICE' AND reference_id=i.id
 AND variant_id=l.variant_id AND warehouse_id=i.warehouse_id) s ON true
 WHERE i.code ~ '^DM-(HD|TH)-' AND i.status='COMPLETED' AND
 (s.n<>1 OR s.qty IS DISTINCT FROM CASE WHEN i.type='SALE' THEN -l.quantity ELSE l.quantity END)
 UNION ALL
 SELECT 'completed_purchase_stock',count(*) FROM purchase_order_items l JOIN purchase_orders p ON p.id=l.purchase_order_id LEFT JOIN LATERAL
 (SELECT sum(quantity) qty,count(*) n FROM stock_movements WHERE reference_type='PURCHASE_ORDER' AND reference_id=p.id
 AND variant_id=l.variant_id AND warehouse_id=p.warehouse_id) s ON true
 WHERE p.code LIKE 'DM-PN-%' AND p.status='COMPLETED' AND (s.n<>1 OR s.qty IS DISTINCT FROM l.quantity)
 UNION ALL
 SELECT 'draft_cancelled_stock',count(*) FROM stock_movements s WHERE
 (s.reference_type='INVOICE' AND EXISTS(SELECT 1 FROM invoices i WHERE i.id=s.reference_id AND i.code ~ '^DM-(HD|TH)-' AND i.status<>'COMPLETED')) OR
 (s.reference_type='PURCHASE_ORDER' AND EXISTS(SELECT 1 FROM purchase_orders p WHERE p.id=s.reference_id AND p.code LIKE 'DM-PN-%' AND p.status<>'COMPLETED'))
 UNION ALL
 SELECT 'stock_signs',count(*) FROM stock_movements s JOIN product_variants v ON v.id=s.variant_id WHERE v.sku LIKE 'DM-SKU-%' AND
 ((s.type IN ('OUT','TRANSFER_OUT') AND s.quantity>=0) OR (s.type IN ('IN','RETURN','TRANSFER_IN') AND s.quantity<=0))
 UNION ALL
 SELECT 'negative_historical_stock',count(*) FROM (
 SELECT sum(s.quantity) OVER(PARTITION BY s.variant_id,s.warehouse_id ORDER BY s.created_at,s.id) balance
 FROM stock_movements s JOIN product_variants v ON v.id=s.variant_id WHERE v.sku LIKE 'DM-SKU-%') b WHERE b.balance<0
 UNION ALL
 SELECT 'transfer_pairs',count(*) FROM stock_transfers t JOIN product_variants v ON v.id=t.variant_id LEFT JOIN LATERAL
 (SELECT count(*) n,sum(s.quantity) qty,
 count(*) FILTER(WHERE s.type='TRANSFER_OUT' AND s.warehouse_id=t.from_warehouse_id AND s.quantity=-t.quantity) out_n,
 count(*) FILTER(WHERE s.type='TRANSFER_IN' AND s.warehouse_id=t.to_warehouse_id AND s.quantity=t.quantity) in_n
 FROM stock_movements s WHERE s.reference_type='STOCK_TRANSFER' AND s.reference_id=t.id) m ON true
 WHERE v.sku LIKE 'DM-SKU-%' AND ((t.status='COMPLETED' AND (m.n<>2 OR m.qty<>0 OR m.out_n<>1 OR m.in_n<>1)) OR (t.status<>'COMPLETED' AND m.n<>0))
 UNION ALL
 SELECT 'stocktake_differences',count(*) FROM stocktake_items i JOIN stocktakes st ON st.id=i.stocktake_id
 WHERE st.code LIKE 'DM-KK-%' AND i.actual_quantity IS NOT NULL AND i.difference<>i.actual_quantity-i.system_quantity
 UNION ALL
 SELECT 'approved_stocktake_ledger',count(*) FROM stocktake_items i JOIN stocktakes st ON st.id=i.stocktake_id LEFT JOIN LATERAL
 (SELECT coalesce(sum(quantity),0) qty FROM stock_movements WHERE reference_type='STOCKTAKE' AND reference_id=st.id AND variant_id=i.variant_id) m ON true
 WHERE st.code LIKE 'DM-KK-%' AND st.status='APPROVED' AND i.difference<>m.qty
 UNION ALL
 SELECT 'payroll_arithmetic',count(*) FROM payrolls p JOIN employees e ON e.id=p.employee_id WHERE e.code LIKE 'DM-NV%' AND
 (p.total_income<>p.attendance_salary+p.ot_amount+p.allowance+p.bonus_amount OR
 p.net_salary<>p.total_income-p.insurance_deduction-p.pit_amount-p.other_deduction OR
 p.attendance_salary<>round(p.base_salary*p.work_days/p.standard_days,0) OR
 p.net_salary<0 OR (p.status='PAID')<>(p.paid_at IS NOT NULL))
 UNION ALL
 SELECT 'payroll_attendance',count(*) FROM payrolls p JOIN employees e ON e.id=p.employee_id LEFT JOIN LATERAL
 (SELECT sum(CASE WHEN status='LEAVE' THEN 1 WHEN status='ABSENT' THEN 0 ELSE work_amount END) days,sum(ot_hours) ot
 FROM attendances WHERE employee_id=e.id AND to_char(work_date,'YYYY-MM')=p.period) a ON true
 WHERE e.code LIKE 'DM-NV%' AND (p.work_days IS DISTINCT FROM a.days OR p.ot_hours IS DISTINCT FROM a.ot)
 UNION ALL
 SELECT 'matched_bank_amounts',count(*) FROM bank_transactions b LEFT JOIN invoices i ON i.id=b.matched_invoice_id
 WHERE b.txn_id LIKE 'DM-BANK-%' AND b.status='MATCHED' AND
 (i.id IS NULL OR b.amount<>i.total_amount OR i.status<>'COMPLETED' OR i.payment_method<>'TRANSFER')
 UNION ALL
 SELECT 'demo_catalog_size',CASE WHEN (SELECT count(*) FROM product_variants WHERE sku LIKE 'DM-SKU-%')=200 THEN 0 ELSE 1 END
 UNION ALL
 SELECT 'demo_business_coverage',count(*) FROM (VALUES
 ((SELECT count(*) FROM invoices WHERE code LIKE 'DM-HD-%')),
 ((SELECT count(*) FROM invoices WHERE code LIKE 'DM-TH-%')),
 ((SELECT count(*) FROM purchase_orders WHERE code LIKE 'DM-PN-%')),
 ((SELECT count(*) FROM supplier_payments WHERE code LIKE 'DM-PC-%')),
 ((SELECT count(*) FROM stock_transfers t JOIN product_variants v ON v.id=t.variant_id WHERE v.sku LIKE 'DM-SKU-%')),
 ((SELECT count(*) FROM stocktakes WHERE code LIKE 'DM-KK-%')),
 ((SELECT count(*) FROM payrolls p JOIN employees e ON e.id=p.employee_id WHERE e.code LIKE 'DM-NV%')),
 ((SELECT count(*) FROM bank_transactions WHERE txn_id LIKE 'DM-BANK-%'))
 ) t(n) WHERE n=0
 UNION ALL
 SELECT 'tax_effectivity',count(*) FROM invoice_items l JOIN invoices i ON i.id=l.invoice_id
 JOIN tax_categories t ON t.id=l.tax_category_id WHERE i.code ~ '^DM-(HD|TH)-' AND
 (i.created_at::date<t.effective_from OR (t.effective_to IS NOT NULL AND i.created_at::date>=t.effective_to) OR l.tax_rate<>t.rate)
 UNION ALL
 SELECT 'stocktake_system_snapshot',count(*) FROM stocktake_items i JOIN stocktakes st ON st.id=i.stocktake_id LEFT JOIN LATERAL
 (SELECT coalesce(sum(quantity),0) qty FROM stock_movements WHERE variant_id=i.variant_id AND warehouse_id=st.warehouse_id
 AND created_at<st.created_at) m ON true WHERE st.code LIKE 'DM-KK-%' AND i.system_quantity<>m.qty
 UNION ALL
 SELECT 'unapproved_stocktake_ledger',count(*) FROM stock_movements m JOIN stocktakes s ON s.id=m.reference_id
 WHERE m.reference_type='STOCKTAKE' AND s.code LIKE 'DM-KK-%' AND s.status<>'APPROVED'
 UNION ALL
 SELECT 'return_quantities',count(*) FROM invoice_items r JOIN invoices ri ON ri.id=r.invoice_id
 LEFT JOIN invoices si ON si.code=replace(ri.code,'DM-TH-','DM-HD-')||'-01' AND si.status='COMPLETED'
 LEFT JOIN invoice_items s ON s.invoice_id=si.id AND s.variant_id=r.variant_id
 WHERE ri.code LIKE 'DM-TH-%' AND (s.id IS NULL OR r.quantity>s.quantity)
)
SELECT check_name,failures FROM checks ORDER BY check_name;
