import type { RoleCode } from '@/shared/types/auth.type'

// Tên hiển thị tiếng Việt của vai trò, lấy từ bảng roles trong db/init.sql
const ROLE_LABELS: Record<RoleCode, string> = {
  ADMIN: 'Quản trị viên',
  OWNER: 'Chủ doanh nghiệp',
  HR_STAFF: 'Nhân sự',
  WAREHOUSE_STAFF: 'Nhân viên kho',
  SALES_STAFF: 'Nhân viên bán hàng',
  ACCOUNTANT: 'Kế toán',
  TAX_REVIEWER: 'Người duyệt thuế'
}

const ROLE_COLORS: Record<RoleCode, string> = {
  ADMIN: 'gold',
  OWNER: 'geekblue',
  HR_STAFF: 'magenta',
  WAREHOUSE_STAFF: 'cyan',
  SALES_STAFF: 'green',
  ACCOUNTANT: 'purple',
  TAX_REVIEWER: 'orange'
}

export { ROLE_LABELS, ROLE_COLORS }
