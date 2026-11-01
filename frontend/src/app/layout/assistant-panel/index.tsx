import { useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { AIPanel, StateView } from '@/shared/design-system'
import { useLayer } from '@/shared/design-system/internal/useLayer'
import AssistantConversation from '@/app/pages/assistant/components/conversation'

interface AssistantSidePanelProps {
  /** Đóng thì chỉ ẩn: panel luôn mounted để câu hỏi đang chờ và câu trả lời về sau không bị mất */
  open: boolean
  sessionId: string
  onClose: () => void
  /** Chuyển hội thoại sang trang Trợ lý; panel bắt đầu phiên mới cho lần mở sau */
  onExpanded: () => void
}

/**
 * Panel phải 400 px (ContextualAIPanel): cùng lõi hội thoại với trang Trợ lý.
 * - Dưới 1600 px: nổi bên phải dưới TopBar (có bóng), không bóp cột nội dung. Từ 1600 px: cột cạnh nội dung.
 * - Esc đóng khi focus đang ở trong panel và panel là lớp trên cùng.
 */
const AssistantSidePanel = ({ open, sessionId, onClose, onExpanded }: AssistantSidePanelProps) => {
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
      className='fixed top-[var(--layout-topbar-h)] right-0 bottom-0 z-[var(--z-panel)] flex shadow-[var(--shadow-panel)] min-[1600px]:static min-[1600px]:z-auto min-[1600px]:shadow-none'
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
