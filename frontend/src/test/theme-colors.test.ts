import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join, relative } from 'node:path'

// Đợt 7 bật lại giao diện tối. index.css chỉ trỏ các thang màu blue, slate, cyan, green, amber, red, orange
// sang token của design system (đổi theo data-theme). Thang màu Tailwind khác và nền trắng gắn cứng
// giữ nguyên màu sáng ở theme tối, nên không được dùng trong code giao diện.
const SRC = join(__dirname, '..')
const UNMAPPED =
  /\b(?:bg|text|border|ring|from|to|via|fill|stroke|divide|outline)-(?:emerald|rose|violet|purple|pink|indigo|teal|lime|yellow|sky|fuchsia|zinc|gray|neutral|stone)-\d{2,3}\b|\bbg-white\b|\bbg-black\b|\btext-black\b/

const walk = (dir: string): string[] =>
  readdirSync(dir).flatMap((name) => {
    const path = join(dir, name)
    if (statSync(path).isDirectory()) return walk(path)
    return /\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name) ? [path] : []
  })

it('UI code only uses colour classes that follow the light/dark theme', () => {
  const offenders = walk(SRC).flatMap((file) =>
    readFileSync(file, 'utf8')
      .split('\n')
      .map((line, i) => [line, i] as const)
      .filter(([line]) => UNMAPPED.test(line))
      .map(([line, i]) => `${relative(SRC, file)}:${i + 1}: ${line.trim()}`)
  )
  expect(offenders).toEqual([])
})
