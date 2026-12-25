import '@testing-library/jest-dom/vitest'

// jsdom không có matchMedia; nhân vật trợ lý (page-mascot) và hiệu ứng hiện chữ hỏi nó: coi như không khớp media nào
if (!window.matchMedia) {
  Object.defineProperty(window, 'matchMedia', {
    writable: true,
    value: (query: string) => ({
      matches: false,
      media: query,
      onchange: null,
      addListener: () => undefined,
      removeListener: () => undefined,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
      dispatchEvent: () => false
    })
  })
}
import { __resetRememberedState } from '@/shared/hook/useRememberedState'

// Bộ lọc danh sách được nhớ trong bộ nhớ module: xóa sau mỗi test để test không ảnh hưởng nhau
afterEach(() => __resetRememberedState())
