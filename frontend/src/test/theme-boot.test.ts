import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { THEME_STORAGE_KEY } from '@/shared/hook/useThemeMode'

// Review Đợt 7 #3: người đã chọn tối không được thấy nền trắng trong lúc tải bundle.
// index.html phải đặt data-theme từ localStorage trước khi CSS và script của app được nạp.
const html = readFileSync(join(__dirname, '../../index.html'), 'utf8')

it('index.html applies the saved dark theme before the app bundle loads', () => {
  const boot = /<script>([\s\S]*?)<\/script>/.exec(html)
  expect(boot).not.toBeNull()
  expect(boot?.[1]).toContain(`'${THEME_STORAGE_KEY}'`)
  expect(html.indexOf(boot?.[0] ?? '')).toBeLessThan(html.indexOf('/src/app/index.tsx'))

  // Chạy đúng đoạn script đó trong jsdom
  const run = (stored: string | null) => {
    delete document.documentElement.dataset.theme
    localStorage.clear()
    if (stored) localStorage.setItem(THEME_STORAGE_KEY, stored)
    new Function(boot?.[1] ?? '')()
    return document.documentElement.dataset.theme
  }
  expect(run('dark')).toBe('dark')
  expect(run('light')).toBeUndefined()
  expect(run(null)).toBeUndefined()
  delete document.documentElement.dataset.theme
  localStorage.clear()
})
