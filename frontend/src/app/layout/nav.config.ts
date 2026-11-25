import type { IconName, NavSection } from '@/shared/design-system'
import { MENU_ITEMS } from '@/shared/constants/menu.constant'
import type { RoleCode } from '@/shared/types/auth.type'

// Nhóm menu theo design system (ui_kits/web-app/shell.jsx). Nhãn và quyền vẫn lấy từ MENU_ITEMS,
// ở đây chỉ quyết định mục nằm nhóm nào, dùng icon gì và có phải mục AI (icon cyan) không.
const NAV_GROUPS: Array<{ title?: string; items: Array<[path: string, icon: IconName, ai?: true]> }> = [
  {
    items: [
      ['/', 'home'],
      ['/assistant', 'robot', true],
      ['/legal', 'book', true]
    ]
  },
  {
    title: 'Bán hàng',
    items: [
      ['/invoices', 'shopping-cart'],
      ['/customers', 'contacts']
    ]
  },
  {
    title: 'Kho & mua hàng',
    items: [
      ['/products', 'shopping'],
      ['/purchase-orders', 'inbox'],
      ['/stocktakes', 'audit'],
      ['/suppliers', 'shop']
    ]
  },
  {
    title: 'Tài chính & thuế',
    items: [
      ['/bank-transactions', 'bank'],
      ['/tax-categories', 'percentage'],
      ['/tax-alerts', 'warning', true],
      ['/salary-rules', 'calculator'],
      ['/payrolls', 'money-collect']
    ]
  },
  {
    title: 'Nhân sự',
    items: [
      ['/employees', 'team'],
      ['/attendances', 'calendar'],
      ['/leave-requests', 'file-text']
    ]
  },
  {
    title: 'Hệ thống',
    items: [
      ['/company', 'shop'],
      ['/admin/users', 'user']
    ]
  }
]

const GROUPED_PATHS = new Set(NAV_GROUPS.flatMap((g) => g.items.map(([p]) => p)))

/** Các nhóm menu người dùng được thấy: một mục hiện nếu không giới hạn quyền hoặc người dùng có ít nhất một quyền khớp */
export function buildNavSections(roles: RoleCode[]): NavSection[] {
  const allowed = new Map(
    MENU_ITEMS.filter((item) => !item.roles || item.roles.some((r) => roles.includes(r))).map((item) => [
      item.path,
      item.label
    ])
  )
  const sections = NAV_GROUPS.map((g) => ({
    title: g.title,
    items: g.items
      .filter(([path]) => allowed.has(path))
      .map(([path, icon, ai]) => ({ key: path, label: allowed.get(path)!, icon, ...(ai ? { ai } : {}) }))
  }))
  // Mục mới thêm vào MENU_ITEMS mà chưa xếp nhóm: đặt cuối "Hệ thống" để không bị mất
  const extra = [...allowed].filter(([path]) => !GROUPED_PATHS.has(path))
  if (extra.length) {
    sections[sections.length - 1].items.push(
      ...extra.map(([path, label]) => ({ key: path, label, icon: 'appstore' as const }))
    )
  }
  return sections.filter((s) => s.items.length > 0)
}

/** Mục menu ứng với đường dẫn hiện tại: khớp tiền tố dài nhất; "/" chỉ khớp đúng trang chủ */
export function findActiveKey(pathname: string, keys: string[]): string | undefined {
  return keys
    .filter((k) => (k === '/' ? pathname === '/' : pathname === k || pathname.startsWith(k + '/')))
    .sort((a, b) => b.length - a.length)[0]
}

/** Nhãn của trang hiện tại cho breadcrumb */
export function findNavLabel(pathname: string): string | undefined {
  const key = findActiveKey(
    pathname,
    MENU_ITEMS.map((m) => m.path)
  )
  return MENU_ITEMS.find((m) => m.path === key)?.label
}

/** Đường dẫn trang danh sách (mục menu) chứa đường dẫn hiện tại, vd. /products/9 → /products */
export function findNavPath(pathname: string): string | undefined {
  return findActiveKey(
    pathname,
    MENU_ITEMS.map((m) => m.path)
  )
}
