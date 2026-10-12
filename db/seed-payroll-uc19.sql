-- Seed test UC19 Tính lương (dev only). Chạy sau khi đã có NV-DASH-* (seed UC20).
-- docker exec -i smallbiz-postgres psql -U postgres -d smallbiz_manager < db/seed-payroll-uc19.sql
-- Chạy lại an toàn (ON CONFLICT DO NOTHING + update có điều kiện).

-- Thông tin phục vụ tính thuế/bảo hiểm: NV-01 (1 người phụ thuộc), NV-02 (0),
-- NV-03 cố tình để trống mã số thuế để test cảnh báo 7.1
UPDATE employees SET dependents = 1, personal_tax_code = '0312345678', insurance_no = 'BHXH001'
WHERE code = 'NV-DASH-01' AND dependents IS DISTINCT FROM 1;

UPDATE employees SET dependents = 0, personal_tax_code = '0312345679', insurance_no = 'BHXH002'
WHERE code = 'NV-DASH-02' AND personal_tax_code IS DISTINCT FROM '0312345679';

UPDATE employees SET dependents = 0, insurance_no = 'BHXH003'
WHERE code = 'NV-DASH-03' AND insurance_no IS DISTINCT FROM 'BHXH003';

UPDATE employees SET personal_tax_code = NULL
WHERE code = 'NV-DASH-03' AND personal_tax_code IS NOT NULL;

-- Chấm công tháng 9/2026 (ngày thường đi làm đủ công):
-- NV-01: 22 công (1-4,7-11,14-18,21-25,28-30) + 4h OT ngày 30/09
-- NV-02 (vào 15/09): 12 công (15-18,21-25,28-30) + 2h OT ngày 30/09
-- NV-03 (nghỉ 20/09): 14 công (1-4,7-11,14-18)
INSERT INTO attendances (employee_id, work_date, work_amount, status, ot_hours)
SELECT e.id, d.day::date, 1, 'PRESENT',
       CASE WHEN d.day::date = DATE '2026-09-30'
                 AND e.code IN ('NV-DASH-01', 'NV-DASH-02')
            THEN CASE WHEN e.code = 'NV-DASH-01' THEN 4 ELSE 2 END
            ELSE 0 END
FROM (VALUES
    ('NV-DASH-01', ARRAY['2026-09-01','2026-09-02','2026-09-03','2026-09-04','2026-09-07','2026-09-08','2026-09-09','2026-09-10','2026-09-11','2026-09-14','2026-09-15','2026-09-16','2026-09-17','2026-09-18','2026-09-21','2026-09-22','2026-09-23','2026-09-24','2026-09-25','2026-09-28','2026-09-29','2026-09-30']),
    ('NV-DASH-02', ARRAY['2026-09-15','2026-09-16','2026-09-17','2026-09-18','2026-09-21','2026-09-22','2026-09-23','2026-09-24','2026-09-25','2026-09-28','2026-09-29','2026-09-30']),
    ('NV-DASH-03', ARRAY['2026-09-01','2026-09-02','2026-09-03','2026-09-04','2026-09-07','2026-09-08','2026-09-09','2026-09-10','2026-09-11','2026-09-14','2026-09-15','2026-09-16','2026-09-17','2026-09-18'])
) AS seed(code, days)
JOIN employees e ON e.code = seed.code
CROSS JOIN LATERAL unnest(seed.days) AS d(day)
ON CONFLICT (employee_id, work_date) DO NOTHING;
