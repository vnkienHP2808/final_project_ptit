import { createContext, useContext } from 'react'

interface AssistantPanelApi {
  /** Panel phải đang mở (luôn false ở trang /assistant) */
  open: boolean
  toggle: () => void
  close: () => void
}

// MainLayout giữ trạng thái panel; nút "Hỏi trợ lý" trong TopBar đọc qua context này.
// null = không nằm trong MainLayout (vd. test Header riêng): nút không hiện.
const AssistantPanelContext = createContext<AssistantPanelApi | null>(null)

const useAssistantPanel = () => useContext(AssistantPanelContext)

export { AssistantPanelContext, useAssistantPanel }
export type { AssistantPanelApi }
