import { useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { AIPanel, StateView } from '@/shared/design-system'
import { useLayer } from '@/shared/design-system/internal/useLayer'
import AssistantConversation from '@/app/pages/assistant/components/conversation'
import type { InjectedProducts } from './assistant-panel.context'

interface AssistantSidePanelProps {
  /** Đóng thì chỉ ẩn: panel luôn mounted để câu hỏi đang chờ và câu trả lời về sau không bị mất */
  open: boolean
  sessionId: string
  /** Sản phẩm trang chi tiết gửi sang để làm ngữ cảnh câu hỏi */
  injectedProducts?: InjectedProducts
  onClose: () => void
  /** Chuyển hội thoại sang trang Trợ lý; panel bắt đầu phiên mới cho lần mở sau */
  onExpanded: () => void
}

/**
 * Panel phải 400 px (ContextualAIPanel): cùng lõi hội thoại với trang Trợ lý.
 * - Desktop từ 1280 px: cột cạnh nội dung. Màn hình nhỏ hơn dùng panel nổi dưới TopBar.
 * - Esc đóng khi focus đang ở trong panel và panel là lớp trên cùng.
 */
const AssistantSidePanel = ({ open, sessionId, injectedProducts, onClose, onExpanded }: AssistantSidePanelProps) => {
  const navigate = useNavigate()
  const shellRef = useRef<HTMLDivElement>(null)
  const [unavailable, setUnavailable] = useState(false)
  // Lớp nổi mở sau (SidePanel nguồn trích dẫn, danh sách Combobox, Dialog) nhận Esc trước
  useLayer(open, () => {
    if (shellRef.current?.contains(document.activeElement)) onClose()
  })
  return (
    <div
      ref={shellRef}
      hidden={!open}
      className='app-assistant-panel fixed top-[var(--layout-topbar-h)] right-0 bottom-0 z-[var(--z-panel)] flex shrink-0 shadow-[var(--shadow-panel)] xl:static xl:z-auto xl:shadow-none'
    >
      {unavailable ? (
        <AIPanel onClose={onClose}>
          <StateView
            kind='offline'
            compact
            title='Trợ lý AI chưa sẵn sàng'
            description='Máy chủ chưa bật kết nối tới trợ lý AI. Vui lòng thử lại sau hoặc báo quản trị viên.'
          />
        </AIPanel>
      ) : (
        <AssistantConversation
          variant='panel'
          sessionId={sessionId}
          injectedProducts={injectedProducts}
          // Panel luôn mounted và mỗi phiên của panel do FE tạo: không có lịch sử để tải
          loadHistory={false}
          onUnavailable={() => setUnavailable(true)}
          onClose={onClose}
          onExpand={() => {
            navigate(`/assistant?session=${encodeURIComponent(sessionId)}`)
            onExpanded()
          }}
        />
      )}
    </div>
  )
}

export default AssistantSidePanel
