import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'

const dsDir = join(__dirname)
const tokenText = readdirSync(join(dsDir, 'tokens'))
  .map((f) => readFileSync(join(dsDir, 'tokens', f), 'utf8'))
  .join('\n')
const defined = new Set([...tokenText.matchAll(/(--[\w-]+)\s*:/g)].map((m) => m[1]))
const indexCss = readFileSync(join(dsDir, '../../app/styles/index.css'), 'utf8')
const themeBlock = indexCss.split('@theme')[1] ?? ''

describe('Tailwind @theme ↔ design tokens', () => {
  it('has a @theme block', () => expect(themeBlock).not.toBe(''))

  it('every var() it references exists in tokens/*.css', () => {
    const used = [...themeBlock.matchAll(/var\((--[\w-]+)\)/g)].map((m) => m[1])
    expect(used.length).toBeGreaterThan(20)
    expect(used.filter((v) => !defined.has(v))).toEqual([])
  })

  it('fonts.css no longer loads Google Fonts', () => {
    expect(readFileSync(join(dsDir, 'tokens/fonts.css'), 'utf8')).not.toMatch(/fonts\.googleapis/)
  })
})

describe('cascade with Tailwind and Ant Design (final review fixes)', () => {
  it('design-system CSS sits in a cascade layer so Tailwind utilities (mb-2, text-white) still win', () => {
    expect(indexCss).toMatch(/@import '\.\.\/\.\.\/shared\/design-system\/foundation\.css' layer\(base\);/)
    expect(indexCss).toMatch(/@import '\.\.\/\.\.\/shared\/design-system\/components\.css' layer\(components\);/)
    // Reset phần tử (button { color: inherit }…) không được nằm trong components, nếu không sẽ đè màu nút Ant Design
    expect(readFileSync(join(dsDir, 'components.css'), 'utf8')).not.toMatch(/base\.css/)
  })

  it('toasts, overlays and floating layers stack above Ant Design modals (z-index 1000) while antd remains', () => {
    const z = (name: string) => Number(new RegExp(name + ':\\s*(\\d+)').exec(indexCss)?.[1])
    expect(z('--z-overlay')).toBeGreaterThan(1000)
    expect(z('--z-dialog')).toBeGreaterThan(z('--z-overlay'))
    expect(z('--z-toast')).toBeGreaterThan(2050)
    expect(z('--z-tooltip')).toBeGreaterThan(z('--z-toast'))
  })
})

it('Ant Design styles live in their own layer below the design system and Tailwind utilities', () => {
  const html = readFileSync(join(dsDir, '../../../index.html'), 'utf8')
  // Khai báo sớm nhất trong <head> để thứ tự layer không phụ thuộc thứ tự chèn style của Vite/antd
  expect(html).toMatch(/@layer theme, base, antd, components, utilities;/)
  const root = readFileSync(join(dsDir, '../../app/Root.tsx'), 'utf8')
  expect(root).toMatch(/<StyleProvider layer>/)
})
