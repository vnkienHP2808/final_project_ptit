import type { IconName } from '@/shared/design-system'
import { MENU_ITEMS } from '@/shared/constants/menu.constant'
import type { RoleCode } from '@/shared/types/auth.type'

interface WorkspaceShortcut {
  path: string
  label: string
  icon: IconName
  description: string
  ai?: boolean
}

// Mô tả ngắn và icon theo từng màn hình; nhãn và quyền vẫn lấy từ MENU_ITEMS để không lệch sidebar
const SHORTCUT_META: Record<string, { icon: IconName; description: string }> = {
  '/assistant': { icon: 'robot', description: 'Hỏi đáp thuế, kế toán kèm trích dẫn pháp luật' },
  '/legal': { icon: 'book', description: 'Tra cứu văn bản pháp luật và quy định' },
  '/company': { icon: 'shop', description: 'Thông tin doanh nghiệp, tài khoản ngân hàng và hồ sơ thuế' },
  '/customers': { icon: 'contacts', description: 'Quản lý khách hàng và công nợ phải thu' },
  '/suppliers': { icon: 'shop', description: 'Nhà cung cấp và công nợ phải trả' },
  '/products': { icon: 'shopping', description: 'Danh mục sản phẩm, biến thể và mã vạch' },
  '/invoices': { icon: 'shopping-cart', description: 'Lập hóa đơn bán hàng, thanh toán và trả hàng' },
  '/stocktakes': { icon: 'audit', description: 'Kiểm kê và điều chỉnh tồn kho' },
  '/bank-transactions': { icon: 'bank', description: 'Đối soát giao dịch ngân hàng với hóa đơn' },
  '/purchase-orders': { icon: 'inbox', description: 'Phiếu nhập hàng từ nhà cung cấp' },
  '/tax-categories': { icon: 'percentage', description: 'Danh mục mức thuế VAT áp dụng cho sản phẩm' },
  '/tax-alerts': { icon: 'warning', description: 'Theo dõi cảnh báo thuế suất của sản phẩm' },
  '/salary-rules': { icon: 'calculator', description: 'Quy tắc tính lương, bảo hiểm và thuế TNCN' },
  '/payrolls': { icon: 'money-collect', description: 'Bảng lương và chi phí nhân sự theo tháng' },
  '/employees': { icon: 'team', description: 'Hồ sơ nhân viên và phân công vai trò' },
  '/attendances': { icon: 'calendar', description: 'Chấm công, ngày nghỉ và ngày lễ' },
  '/leave-requests': { icon: 'file-text', description: 'Tạo và theo dõi đơn nghỉ phép' },
  '/admin/users': { icon: 'user', description: 'Tài khoản người dùng và phân quyền' }
}

// Thứ tự ưu tiên lối tắt theo vai trò; mục nào không được phân quyền sẽ bị lọc bỏ ở dưới
const ROLE_SHORTCUT_ORDER: Partial<Record<RoleCode, string[]>> = {
  ADMIN: ['/company', '/admin/users', '/leave-requests'],
  OWNER: ['/company', '/admin/users', '/leave-requests'],
  HR_STAFF: ['/admin/users', '/employees', '/leave-requests'],
  WAREHOUSE_STAFF: ['/products', '/purchase-orders', '/stocktakes', '/suppliers', '/tax-categories', '/leave-requests'],
  SALES_STAFF: ['/invoices', '/customers', '/leave-requests'],
  ACCOUNTANT: [
    '/bank-transactions',
    '/suppliers',
    '/tax-alerts',
    '/payrolls',
    '/salary-rules',
    '/attendances',
    '/tax-categories',
    '/purchase-orders',
    '/products',
    '/leave-requests'
  ],
  TAX_REVIEWER: ['/leave-requests']
}

// Hai tiện ích mọi vai trò đều dùng được, tách thành khối riêng bên dưới
const UTILITY_PATHS = ['/assistant', '/legal']

const toShortcut = (path: string, label: string): WorkspaceShortcut => {
  const meta = SHORTCUT_META[path] ?? { icon: 'appstore' as const, description: '' }
  return {
    path,
    label,
    icon: meta.icon,
    description: meta.description,
    ...(UTILITY_PATHS.includes(path) ? { ai: true } : {})
  }
}

const isAllowed = (roles: RoleCode[], item: (typeof MENU_ITEMS)[number]) =>
  !item.roles || item.roles.some((role) => roles.includes(role))

/** Lối tắt nghiệp vụ theo vai trò: chỉ gồm mục người dùng được phép, xếp theo thứ tự ưu tiên của vai trò */
const buildRoleShortcuts = (roles: RoleCode[]): WorkspaceShortcut[] => {
  const allowed = MENU_ITEMS.filter(
    (item) =>
      item.path !== '/' && !UTILITY_PATHS.includes(item.path) && isAllowed(roles, item) && SHORTCUT_META[item.path]
  )
  const allowedByPath = new Map(allowed.map((item) => [item.path, item.label]))
  const ordered: string[] = []
  for (const role of roles) {
    for (const path of ROLE_SHORTCUT_ORDER[role] ?? []) {
      if (allowedByPath.has(path) && !ordered.includes(path)) ordered.push(path)
    }
  }
  for (const item of allowed) {
    if (!ordered.includes(item.path)) ordered.push(item.path)
  }
  return ordered.map((path) => toShortcut(path, allowedByPath.get(path)!))
}

/** Tiện ích chung: Trợ lý thuế và Kho luật (mọi vai trò đã đăng nhập đều có quyền) */
const buildUtilityShortcuts = (roles: RoleCode[]): WorkspaceShortcut[] =>
  MENU_ITEMS.filter((item) => UTILITY_PATHS.includes(item.path) && isAllowed(roles, item)).map((item) =>
    toShortcut(item.path, item.label)
  )

export type { WorkspaceShortcut }
export { buildRoleShortcuts, buildUtilityShortcuts }
