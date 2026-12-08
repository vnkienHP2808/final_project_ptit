import type { ImportCard } from './use-assistant-import'

// Thẻ đọc file theo cuộc trò chuyện, ở mức module: panel và trang Trợ lý dùng chung, mở rộng panel không mất thẻ. Chỉ
// trong bộ nhớ của tab (file không lưu lên máy chủ), tải lại trang là mất.
//
// Thẻ thuộc một tài khoản (owner = userId). Đăng xuất chỉ chuyển sang /login, không tải lại trang: người đăng nhập sau
// trong cùng tab không được thấy thẻ (file, giá nhập) của người trước. Người sau đính kèm thì bỏ hết thẻ cũ; kết quả về
// muộn của người trước thì bỏ qua.
type Owner = number | null
const cardsBySession = new Map<string, ImportCard[]>()
const listeners = new Set<() => void>()
const NONE: ImportCard[] = []
let currentOwner: Owner = null

const notify = () => listeners.forEach((listener) => listener())

export const importCardStore = {
  get: (owner: Owner, sessionId: string) => (owner === currentOwner && cardsBySession.get(sessionId)) || NONE,
  /** Thêm thẻ mới; tài khoản khác với chủ các thẻ đang giữ thì bỏ hết thẻ cũ */
  add: (owner: Owner, sessionId: string, card: ImportCard) => {
    if (owner !== currentOwner) {
      cardsBySession.clear()
      currentOwner = owner
    }
    cardsBySession.set(sessionId, [...(cardsBySession.get(sessionId) ?? NONE), card])
    notify()
  },
  /** Sửa thẻ đã có; lời gọi của tài khoản trước (kết quả về muộn) bị bỏ qua */
  update: (owner: Owner, sessionId: string, change: (cards: ImportCard[]) => ImportCard[]) => {
    const cards = cardsBySession.get(sessionId)
    if (owner !== currentOwner || !cards) return
    cardsBySession.set(sessionId, change(cards))
    notify()
  },
  /** Xóa cuộc trò chuyện thì bỏ thẻ (và file) của cuộc đó khỏi bộ nhớ */
  remove: (sessionId: string) => {
    if (cardsBySession.delete(sessionId)) notify()
  },
  subscribe: (listener: () => void) => {
    listeners.add(listener)
    return () => {
      listeners.delete(listener)
    }
  }
}

/** Chỉ cho test: mỗi test bắt đầu không có thẻ */
export const resetImportCards = () => {
  cardsBySession.clear()
  currentOwner = null
  notify()
}
