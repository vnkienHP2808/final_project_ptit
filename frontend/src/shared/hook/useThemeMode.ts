import { useCallback, useSyncExternalStore } from 'react'

export type ThemeMode = 'light' | 'dark'

export const THEME_STORAGE_KEY = 'sb-theme'

// Tạm tắt giao diện tối toàn app: các trang cũ (Ant Design + class Tailwind gắn cứng nền trắng) chưa đọc được ở nền tối.
// Bật lại (true) khi các trang đã chuyển sang design system.
export const DARK_MODE_ENABLED = false

// Trạng thái dùng chung cho mọi nơi gọi hook (TopBar, theme Ant Design…): đổi ở một chỗ, chỗ khác cập nhật theo
const listeners = new Set<() => void>()

function readStored(): ThemeMode {
  try {
    return window.localStorage.getItem(THEME_STORAGE_KEY) === 'dark' ? 'dark' : 'light'
  } catch {
    // Trình duyệt chặn localStorage (chế độ riêng tư): dùng theme sáng
    return 'light'
  }
}

function apply(mode: ThemeMode) {
  if (mode === 'dark') document.documentElement.dataset.theme = 'dark'
  else delete document.documentElement.dataset.theme
}

function currentMode(): ThemeMode {
  return document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light'
}

function setMode(mode: ThemeMode) {
  apply(mode)
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, mode)
  } catch {
    // Không lưu được thì chỉ áp dụng cho phiên hiện tại
  }
  listeners.forEach((l) => l())
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

let initialized = false

/** Chế độ sáng/tối: đặt data-theme="dark" trên <html>, nhớ lựa chọn trong localStorage (khóa sb-theme) */
const useThemeMode = ({ enabled = DARK_MODE_ENABLED }: { enabled?: boolean } = {}) => {
  // Khi tắt: luôn sáng, bỏ qua lựa chọn tối đã lưu từ trước (không xóa, để bật lại vẫn nhớ)
  const wanted: ThemeMode = enabled ? readStored() : 'light'
  if (!initialized || currentMode() !== wanted) {
    initialized = true
    apply(wanted)
  }
  const mode = useSyncExternalStore(subscribe, currentMode, () => 'light' as ThemeMode)
  const toggle = useCallback(() => {
    if (enabled) setMode(currentMode() === 'dark' ? 'light' : 'dark')
  }, [enabled])
  return { mode, toggle }
}

export default useThemeMode
