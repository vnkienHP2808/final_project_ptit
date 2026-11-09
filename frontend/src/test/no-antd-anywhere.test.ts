import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join } from 'node:path'

// Đợt 7: Ant Design đã gỡ hẳn. Không file nào trong src được import antd, @ant-design/icons hay @ant-design/cssinjs.
// Riêng @ant-design/icons-svg được giữ: Icon của design system lấy dữ liệu hình vẽ từ đó (không kéo antd theo).
const SRC = join(__dirname, '..')
const FORBIDDEN = /from ['"](antd(\/[^'"]*)?|@ant-design\/icons(\/[^'"]*)?|@ant-design\/cssinjs(\/[^'"]*)?)['"]/

const walk = (dir: string): string[] =>
  readdirSync(dir).flatMap((name) => {
    const path = join(dir, name)
    return statSync(path).isDirectory() ? walk(path) : /\.(ts|tsx)$/.test(name) ? [path] : []
  })

it('no source file imports Ant Design any more', () => {
  const offenders = walk(SRC)
    .filter((f) => !f.endsWith('no-antd-anywhere.test.ts'))
    .filter((f) => FORBIDDEN.test(readFileSync(f, 'utf8')))
    .map((f) => f.slice(SRC.length + 1))
  expect(offenders).toEqual([])
})

it('package.json no longer depends on antd', () => {
  const pkg = JSON.parse(readFileSync(join(SRC, '../package.json'), 'utf8'))
  const deps = { ...pkg.dependencies, ...pkg.devDependencies }
  expect(
    Object.keys(deps).filter((d) => d === 'antd' || d === '@ant-design/icons' || d === '@ant-design/cssinjs')
  ).toEqual([])
  expect(deps['@ant-design/icons-svg']).toBeDefined()
})

it('index.html no longer reserves a cascade layer for antd', () => {
  const html = readFileSync(join(SRC, '../index.html'), 'utf8')
  expect(html).toMatch(/@layer theme, base, components, utilities;/)
  expect(html).not.toMatch(/antd/)
})
