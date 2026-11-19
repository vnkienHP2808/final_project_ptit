import { createContext, useContext } from 'react'
import type { ContextProduct } from '@/app/pages/assistant/assistant.type'

interface AssistantPanelApi {
  /** Panel phải đang mở (luôn false ở trang /assistant) */
  open: boolean
  toggle: () => void
  close: () => void
  /** Mở panel và thêm sản phẩm vào ngữ cảnh câu hỏi (tối đa 3, không trùng); hội thoại đang có giữ nguyên */
  openWith: (products: ContextProduct[]) => void
  /** Mở panel và điền sẵn câu hỏi (không tự gửi), vd. "Hỏi trợ lý về văn bản này" ở trang đọc Kho luật */
  openWithDraft: (text: string) => void
}

/** Lần thêm sản phẩm từ ngoài vào panel; key tăng mỗi lần để panel biết có yêu cầu mới */
interface InjectedProducts {
  items: ContextProduct[]
  key: number
  /** Câu điền sẵn vào ô nhập */
  draft?: string
}

// MainLayout giữ trạng thái panel; nút "Hỏi trợ lý" trong TopBar đọc qua context này.
// null = không nằm trong MainLayout (vd. test Header riêng): nút không hiện.
const AssistantPanelContext = createContext<AssistantPanelApi | null>(null)

const useAssistantPanel = () => useContext(AssistantPanelContext)

export { AssistantPanelContext, useAssistantPanel }
export type { AssistantPanelApi, InjectedProducts }
