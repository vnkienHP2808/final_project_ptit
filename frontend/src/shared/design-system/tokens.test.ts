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

describe('cascade layers after removing Ant Design', () => {
  it('design-system CSS sits in a cascade layer so Tailwind utilities (mb-2, text-white) still win', () => {
    expect(indexCss).toMatch(/@import '\.\.\/\.\.\/shared\/design-system\/foundation\.css' layer\(base\);/)
    expect(indexCss).toMatch(/@import '\.\.\/\.\.\/shared\/design-system\/components\.css' layer\(components\);/)
    // Reset phần tử (button { color: inherit }…) nằm ở base để class Tailwind và component sb-* đều đè được
    expect(readFileSync(join(dsDir, 'components.css'), 'utf8')).not.toMatch(/base\.css/)
  })

  it('uses the design-system z-index scale again (no Ant Design override left)', () => {
    expect(indexCss).not.toMatch(/--z-(overlay|dialog|toast|tooltip)\s*:/)
    const spacing = readFileSync(join(dsDir, 'tokens/spacing.css'), 'utf8')
    const z = (name: string) => Number(new RegExp(name + ':\\s*(\\d+)').exec(spacing)?.[1])
    expect(z('--z-dialog')).toBeGreaterThan(z('--z-overlay'))
    expect(z('--z-toast')).toBeGreaterThan(z('--z-dialog'))
    expect(z('--z-tooltip')).toBeGreaterThan(z('--z-toast'))
  })

  it('keeps the image lightbox below toasts so error toasts stay readable', () => {
    const extra = readFileSync(join(dsDir, 'extra/extra.css'), 'utf8')
    const lightbox = /\.sb-lightbox\s*\{[^}]*z-index:\s*calc\(var\(--z-dialog\)\s*\+\s*(\d+)\)/.exec(extra)
    const spacing = readFileSync(join(dsDir, 'tokens/spacing.css'), 'utf8')
    const z = (name: string) => Number(new RegExp(name + ':\\s*(\\d+)').exec(spacing)?.[1])
    expect(lightbox).not.toBeNull()
    // Lớp chờ toàn trang dùng z-toast - 1: lightbox phải thấp hơn nữa
    expect(z('--z-dialog') + Number(lightbox?.[1])).toBeLessThan(z('--z-toast') - 1)
  })

  it('declares the layer order first in <head> without an antd layer', () => {
    const html = readFileSync(join(dsDir, '../../../index.html'), 'utf8')
    expect(html).toMatch(/@layer theme, base, components, utilities;/)
    expect(html).not.toMatch(/antd/)
  })
})
