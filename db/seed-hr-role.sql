-- Bổ sung vai trò Nhân sự cho CSDL đã được khởi tạo trước bản sửa phân quyền.
-- CSDL mới chạy db/seed.sql đã có sẵn role này.
-- Với CSDL đang dùng, chạy file này một lần:
--   psql -U <user> -d <db> -f db/seed-hr-role.sql
INSERT INTO roles (name, code, description)
VALUES (N'Nhân sự', 'HR_STAFF', N'Quản lý tài khoản và hồ sơ nhân viên')
ON CONFLICT (code) DO NOTHING;
