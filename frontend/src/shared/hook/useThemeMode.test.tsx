import { act, renderHook } from '@testing-library/react'
import useThemeMode, { __resetThemeModeForTests, DARK_MODE_ENABLED, THEME_STORAGE_KEY } from './useThemeMode'

beforeEach(() => {
  localStorage.clear()
  delete document.documentElement.dataset.theme
  __resetThemeModeForTests()
})

it('defaults to light, toggles data-theme on <html> and persists it', () => {
  const { result } = renderHook(() => useThemeMode({ enabled: true }))
  expect(result.current.mode).toBe('light')
  expect(document.documentElement.dataset.theme).toBeUndefined()
  act(() => result.current.toggle())
  expect(result.current.mode).toBe('dark')
  expect(document.documentElement.dataset.theme).toBe('dark')
  expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe('dark')
  act(() => result.current.toggle())
  expect(document.documentElement.dataset.theme).toBeUndefined()
  expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe('light')
})

it('restores the saved mode', () => {
  localStorage.setItem(THEME_STORAGE_KEY, 'dark')
  const { result } = renderHook(() => useThemeMode({ enabled: true }))
  expect(result.current.mode).toBe('dark')
  expect(document.documentElement.dataset.theme).toBe('dark')
})

it('ignores garbage in storage and survives a storage that throws', () => {
  localStorage.setItem(THEME_STORAGE_KEY, 'tim')
  expect(renderHook(() => useThemeMode({ enabled: true })).result.current.mode).toBe('light')
  const spy = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
    throw new Error('blocked')
  })
  expect(renderHook(() => useThemeMode({ enabled: true })).result.current.mode).toBe('light')
  spy.mockRestore()
})

it('two hook users stay in sync', () => {
  const a = renderHook(() => useThemeMode({ enabled: true }))
  const b = renderHook(() => useThemeMode({ enabled: true }))
  act(() => a.result.current.toggle())
  expect(b.result.current.mode).toBe('dark')
})

it('dark mode is on app-wide again: by default the hook restores a saved dark choice (Đợt 7)', () => {
  localStorage.setItem(THEME_STORAGE_KEY, 'dark')
  expect(DARK_MODE_ENABLED).toBe(true)
  const { result } = renderHook(() => useThemeMode())
  expect(result.current.mode).toBe('dark')
  expect(document.documentElement.dataset.theme).toBe('dark')
})

it('when switched off (enabled: false), a saved dark choice is ignored and toggle does nothing', () => {
  localStorage.setItem(THEME_STORAGE_KEY, 'dark')
  document.documentElement.dataset.theme = 'dark'
  const { result } = renderHook(() => useThemeMode({ enabled: false }))
  expect(result.current.mode).toBe('light')
  expect(document.documentElement.dataset.theme).toBeUndefined()
  act(() => result.current.toggle())
  expect(result.current.mode).toBe('light')
  expect(document.documentElement.dataset.theme).toBeUndefined()
})

it('toggle still works for the session when the browser blocks storage (Đợt 1 minor #8)', () => {
  const get = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
    throw new Error('blocked')
  })
  const set = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
    throw new Error('blocked')
  })
  const { result } = renderHook(() => useThemeMode({ enabled: true }))
  act(() => result.current.toggle())
  expect(result.current.mode).toBe('dark')
  expect(document.documentElement.dataset.theme).toBe('dark')
  get.mockRestore()
  set.mockRestore()
})
