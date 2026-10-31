import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join } from 'node:path'

// Các trang đã chuyển hẳn sang design system: không được import Ant Design nữa.
// Mỗi đợt chuyển xong trang nào thì thêm tên thư mục trang đó vào đây.
const DONE_PAGES: string[] = [
  'products',
  'invoices',
  'customers',
  'suppliers',
  'purchase-orders',
  'stocktakes',
  'bank-transactions',
  'tax-categories',
  'payrolls',
  'salary-rules',
  'company',
  'employees',
  'attendances',
  'leave-requests',
  'admin-users',
  'dashboard',
  'forbidden',
  'not-found'
]

const walk = (dir: string): string[] =>
  readdirSync(dir).flatMap((name) => {
    const path = join(dir, name)
    return statSync(path).isDirectory() ? walk(path) : /\.tsx?$/.test(name) ? [path] : []
  })

const ANTD_IMPORT = /from ['"](antd|antd\/[^'"]*|@ant-design\/icons[^'"]*)['"]/

it.each(DONE_PAGES.length ? DONE_PAGES : ['(chưa có trang nào)'])('page %s no longer imports Ant Design', (page) => {
  if (!DONE_PAGES.length) return
  const offenders = walk(join(__dirname, page)).filter((f) => ANTD_IMPORT.test(readFileSync(f, 'utf8')))
  expect(offenders).toEqual([])
})
