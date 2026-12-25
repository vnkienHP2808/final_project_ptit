import { buildNavSections, findActiveKey, findNavLabel } from './nav.config'
import { MENU_ITEMS } from '@/shared/constants/menu.constant'
import type { RoleCode } from '@/shared/types/auth.type'
import { ICON_NAMES } from '@/shared/design-system'

const ALL: RoleCode[] = ['ADMIN', 'OWNER', 'ACCOUNTANT', 'SALES_STAFF', 'WAREHOUSE_STAFF', 'HR_STAFF']
const visiblePaths = (roles: RoleCode[]) =>
  buildNavSections(roles)
    .flatMap((s) => s.items.map((i) => i.key))
    .sort()
const legacy = (roles: RoleCode[]) =>
  MENU_ITEMS.filter((i) => !i.roles || i.roles.some((r) => roles.includes(r)))
    .map((i) => i.path)
    .sort()

it.each(ALL)('role %s sees exactly the same items as the old menu', (r) => {
  expect(visiblePaths([r])).toEqual(legacy([r]))
})

it('multi-role user sees the union', () => {
  expect(visiblePaths(['ACCOUNTANT', 'HR_STAFF'])).toEqual(legacy(['ACCOUNTANT', 'HR_STAFF']))
})

it('a user with no roles still sees the items open to everyone', () => {
  expect(visiblePaths([])).toEqual(legacy([]))
  expect(visiblePaths([])).toContain('/')
})

it('every item has a known icon, labels come from MENU_ITEMS and no section is empty', () => {
  for (const s of buildNavSections(ALL)) {
    expect(s.items.length).toBeGreaterThan(0)
    for (const i of s.items) {
      expect(ICON_NAMES).toContain(i.icon)
      expect(i.label).toBe(MENU_ITEMS.find((m) => m.path === i.key)!.label)
    }
  }
})

it('groups items in the design-system order', () => {
  const titles = buildNavSections(ALL).map((s) => s.title ?? '')
  expect(titles).toEqual(['', 'Bán hàng', 'Kho & mua hàng', 'Tài chính & thuế', 'Nhân sự', 'Hệ thống'])
})

it('the tax assistant and Kho luật sit right under Trang chủ for every role, with AI styling', () => {
  for (const roles of [...ALL.map((r) => [r]), []] as RoleCode[][]) {
    const first = buildNavSections(roles)[0]
    expect(first.title).toBeUndefined()
    expect(first.items.map((i) => i.key)).toEqual(['/', '/assistant', '/legal'])
    expect(first.items[1]).toMatchObject({ label: 'Trợ lý thuế', icon: 'robot', ai: true })
    expect(first.items[2]).toMatchObject({ label: 'Kho luật', icon: 'book', ai: true })
    expect(first.items[0].ai).toBeUndefined()
  }
  expect(findNavLabel('/assistant')).toBe('Trợ lý thuế')
  expect(findNavLabel('/legal')).toBe('Kho luật')
})

it('findActiveKey picks the longest matching prefix and keeps "/" exact', () => {
  const keys = ['/', '/products', '/admin/users', '/purchase-orders']
  expect(findActiveKey('/', keys)).toBe('/')
  expect(findActiveKey('/products', keys)).toBe('/products')
  expect(findActiveKey('/products/12/edit', keys)).toBe('/products')
  expect(findActiveKey('/admin/users', keys)).toBe('/admin/users')
  expect(findActiveKey('/productsx', keys)).toBeUndefined()
  expect(findActiveKey('/403', keys)).toBeUndefined()
})

it('findNavLabel gives the breadcrumb label for nested paths', () => {
  expect(findNavLabel('/invoices/5')).toBe('Hóa đơn bán hàng')
  expect(findNavLabel('/khong-co')).toBeUndefined()
})
