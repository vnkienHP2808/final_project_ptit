import { useCallback, useSyncExternalStore } from 'react'

export type ThemeMode = 'light' | 'dark'

export const THEME_STORAGE_KEY = 'sb-theme'

// Bật giao diện tối toàn app (Đợt 7): mọi trang đã chuyển sang design system và đọc được ở nền tối
// (ảnh kiểm tra ở docs/verification/ui-phase7-20261101). Đặt false để tạm tắt mà vẫn nhớ lựa chọn đã lưu.
export const DARK_MODE_ENABLED = true

// Trạng thái dùng chung cho mọi nơi gọi hook (TopBar, Root…): đổi ở một chỗ, chỗ khác cập nhật theo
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

// Lựa chọn của người dùng giữ trong bộ nhớ: chỉ đọc localStorage một lần, và vẫn đổi được trong phiên
// khi trình duyệt chặn localStorage
let chosen: ThemeMode | null = null

function chosenMode(): ThemeMode {
  if (chosen === null) chosen = readStored()
  return chosen
}

function currentMode(): ThemeMode {
  return document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light'
}

function setMode(mode: ThemeMode) {
  chosen = mode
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

/** Chỉ dùng trong test: quên lựa chọn đã nhớ để đọc lại localStorage */
export function __resetThemeModeForTests() {
  chosen = null
}

/** Chế độ sáng/tối: đặt data-theme="dark" trên <html>, nhớ lựa chọn trong localStorage (khóa sb-theme) */
const useThemeMode = ({ enabled = DARK_MODE_ENABLED }: { enabled?: boolean } = {}) => {
  // Khi tắt: luôn sáng, bỏ qua lựa chọn tối đã lưu từ trước (không xóa, để bật lại vẫn nhớ)
  const wanted: ThemeMode = enabled ? chosenMode() : 'light'
  // DOM lệch với lựa chọn (lần đầu, hoặc trang khác vừa đổi): đồng bộ lại thẻ <html>
  if (currentMode() !== wanted) apply(wanted)
  const mode = useSyncExternalStore(subscribe, currentMode, () => 'light' as ThemeMode)
  const toggle = useCallback(() => {
    if (enabled) setMode(chosenMode() === 'dark' ? 'light' : 'dark')
  }, [enabled])
  return { mode, toggle }
}

export default useThemeMode
