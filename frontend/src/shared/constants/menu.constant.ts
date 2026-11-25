import type { RoleCode } from '@/shared/types/auth.type'

interface MenuItemConfig {
  path: string
  label: string
  roles?: RoleCode[] // bỏ trống = mọi người đã đăng nhập
}

// Một nguồn duy nhất cho menu và chặn route, tránh hai nơi lệch nhau (09-routing-and-permission)
const COMPANY_ROLES: RoleCode[] = ['ADMIN', 'OWNER']
const CUSTOMER_ROLES: RoleCode[] = ['SALES_STAFF', 'OWNER']
const SUPPLIER_READ_ROLES: RoleCode[] = ['WAREHOUSE_STAFF', 'ACCOUNTANT', 'OWNER']
// Chỉ kho/chủ được sửa NCC; kế toán chỉ xem và xử lý công nợ
const SUPPLIER_WRITE_ROLES: RoleCode[] = ['WAREHOUSE_STAFF', 'OWNER']
const SUPPLIER_DEBT_ROLES: RoleCode[] = ['ACCOUNTANT', 'OWNER']
const PURCHASE_ORDER_READ_ROLES: RoleCode[] = ['WAREHOUSE_STAFF', 'ACCOUNTANT', 'OWNER']
// Chỉ kho/chủ được lập phiếu nhập; kế toán chỉ tra cứu
const PURCHASE_ORDER_WRITE_ROLES: RoleCode[] = ['WAREHOUSE_STAFF', 'OWNER']
const TAX_CATEGORY_ROLES: RoleCode[] = ['ACCOUNTANT', 'WAREHOUSE_STAFF', 'OWNER']
// Nhân viên kho chỉ được xem danh mục thuế, không được sửa
const TAX_CATEGORY_WRITE_ROLES: RoleCode[] = ['ACCOUNTANT', 'OWNER']
// Cảnh báo thuế suất (Luồng 2): khớp nhóm quyền "tax" của AI service, vai trò khác nhận 403 role_forbidden
const TAX_ALERT_ROLES: RoleCode[] = ['ACCOUNTANT', 'OWNER']
const PRODUCT_READ_ROLES: RoleCode[] = ['WAREHOUSE_STAFF', 'ACCOUNTANT', 'OWNER']
// Kế toán chỉ xem sản phẩm để gắn mức thuế; nhân viên kho/quản lý mới được sửa
const PRODUCT_WRITE_ROLES: RoleCode[] = ['WAREHOUSE_STAFF', 'OWNER']
const INVOICE_ROLES: RoleCode[] = ['SALES_STAFF', 'OWNER']
const STOCKTAKE_ROLES: RoleCode[] = ['WAREHOUSE_STAFF', 'OWNER']
// Đối soát tiền về là việc của kế toán; chủ doanh nghiệp xem và xử lý được toàn bộ
const BANK_TRANSACTION_ROLES: RoleCode[] = ['ACCOUNTANT', 'OWNER']
const SALARY_RULE_ROLES: RoleCode[] = ['ACCOUNTANT', 'OWNER']
const PAYROLL_ROLES: RoleCode[] = ['ACCOUNTANT', 'OWNER']
const ADMIN_USER_ROLES: RoleCode[] = ['ADMIN', 'OWNER', 'HR_STAFF']
const EMPLOYEE_ROLES: RoleCode[] = ['HR_STAFF', 'OWNER']
const ATTENDANCE_ROLES: RoleCode[] = ['ACCOUNTANT', 'OWNER']

const MENU_ITEMS: MenuItemConfig[] = [
  { path: '/', label: 'Trang chủ' },
  { path: '/assistant', label: 'Trợ lý thuế' },
  // Mọi vai trò được tra cứu; tải lên/duyệt chỉ TAX_REVIEWER, OWNER (legal.constant)
  { path: '/legal', label: 'Kho luật' },
  { path: '/company', label: 'Doanh nghiệp', roles: COMPANY_ROLES },
  { path: '/customers', label: 'Khách hàng', roles: CUSTOMER_ROLES },
  { path: '/suppliers', label: 'Nhà cung cấp', roles: SUPPLIER_READ_ROLES },
  { path: '/products', label: 'Sản phẩm', roles: PRODUCT_READ_ROLES },
  { path: '/invoices', label: 'Hóa đơn bán hàng', roles: INVOICE_ROLES },
  { path: '/stocktakes', label: 'Kiểm kê kho', roles: STOCKTAKE_ROLES },
  { path: '/bank-transactions', label: 'Đối soát ngân hàng', roles: BANK_TRANSACTION_ROLES },
  { path: '/purchase-orders', label: 'Phiếu nhập hàng', roles: PURCHASE_ORDER_READ_ROLES },
  { path: '/tax-categories', label: 'Mức thuế VAT', roles: TAX_CATEGORY_ROLES },
  { path: '/tax-alerts', label: 'Cảnh báo thuế', roles: TAX_ALERT_ROLES },
  { path: '/salary-rules', label: 'Quy tắc lương', roles: SALARY_RULE_ROLES },
  { path: '/payrolls', label: 'Bảng lương', roles: PAYROLL_ROLES },
  { path: '/employees', label: 'Nhân viên', roles: EMPLOYEE_ROLES },
  { path: '/attendances', label: 'Chấm công', roles: ATTENDANCE_ROLES },
  { path: '/leave-requests', label: 'Nghỉ phép' },
  { path: '/admin/users', label: 'Tài khoản', roles: ADMIN_USER_ROLES }
]

export {
  MENU_ITEMS,
  COMPANY_ROLES,
  CUSTOMER_ROLES,
  SUPPLIER_READ_ROLES,
  SUPPLIER_WRITE_ROLES,
  SUPPLIER_DEBT_ROLES,
  PURCHASE_ORDER_READ_ROLES,
  PURCHASE_ORDER_WRITE_ROLES,
  TAX_CATEGORY_ROLES,
  TAX_CATEGORY_WRITE_ROLES,
  TAX_ALERT_ROLES,
  PRODUCT_READ_ROLES,
  PRODUCT_WRITE_ROLES,
  INVOICE_ROLES,
  STOCKTAKE_ROLES,
  BANK_TRANSACTION_ROLES,
  SALARY_RULE_ROLES,
  PAYROLL_ROLES,
  ADMIN_USER_ROLES,
  EMPLOYEE_ROLES,
  ATTENDANCE_ROLES
}
export type { MenuItemConfig }
