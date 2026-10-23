import type { RoleCode } from '@/shared/types/auth.type'

interface MenuItemConfig {
  path: string
  label: string
  roles?: RoleCode[] // bỏ trống = mọi người đã đăng nhập
}

// Một nguồn duy nhất cho menu và chặn route, tránh hai nơi lệch nhau (09-routing-and-permission)
const COMPANY_ROLES: RoleCode[] = ['ADMIN', 'OWNER']

const MENU_ITEMS: MenuItemConfig[] = [
  { path: '/', label: 'Trang chủ' },
  { path: '/company', label: 'Doanh nghiệp', roles: COMPANY_ROLES }
]

export { MENU_ITEMS, COMPANY_ROLES }
export type { MenuItemConfig }
