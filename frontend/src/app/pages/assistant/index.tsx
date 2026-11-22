import { useCallback, useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Button, IconButton, Popover, StateView, useConfirm, useToast } from '@/shared/design-system'
import type { ChatSessionSummary } from '@/shared/types/ai.type'
import { newSessionId, plainExcerpt } from './assistant.util'
import AssistantConversation from './components/conversation'
import SessionList from './components/session-list'
import { useAssistantSessions } from './hooks/use-assistant-sessions'

const SESSION_PARAM = 'session'

/** Trang Trợ lý thuế: lịch sử nổi khi mở, phiên đang xem giữ trong ?session=. */
const AssistantPage = () => {
  const [searchParams, setSearchParams] = useSearchParams()
  const sessionId = searchParams.get(SESSION_PARAM)
  const [unavailable, setUnavailable] = useState(false)
  // Phiên do FE vừa tạo và chưa hỏi câu nào: AI chưa có gì để trả về nên không gọi GET /ai/chat/{session_id}.
  // Gửi câu đầu thì bỏ id khỏi đây: quay lại phiên này (Back, chọn lại) phải tải từ server
  const freshIds = useRef(new Set<string>())
  // Bấm lại phiên đang mở trong danh sách: URL không đổi nên tải lại bằng tín hiệu riêng
  const [reloadSignal, setReloadSignal] = useState(0)

  const markUnavailable = useCallback(() => setUnavailable(true), [])
  const { sessions, hasMore, loading, error, loadMore, refresh, remove } = useAssistantSessions(markUnavailable)
  const confirm = useConfirm()
  const toast = useToast()
  const [deletingId, setDeletingId] = useState<string | null>(null)
  const [memorySignal, setMemorySignal] = useState(0)
  const [historyOpen, setHistoryOpen] = useState(false)
  const [confirmingDelete, setConfirmingDelete] = useState(false)

  const openSession = useCallback(
    (id: string, replace = false) => setSearchParams({ [SESSION_PARAM]: id }, { replace }),
    [setSearchParams]
  )

  const startNew = useCallback(
    (replace = false) => {
      const id = newSessionId()
      freshIds.current.add(id)
      openSession(id, replace)
    },
    [openSession]
  )

  useEffect(() => {
    if (!sessionId) startNew(true)
  }, [sessionId, startNew])

  /** Hỏi xác nhận rồi xóa phiên; xóa phiên đang mở thì chuyển sang cuộc trò chuyện mới */
  const deleteSession = async (session: ChatSessionSummary) => {
    // Tiêu đề là câu hỏi đầu tiên, có thể rất dài: hộp xác nhận chỉ lấy khoảng 60 ký tự đầu
    const full = plainExcerpt(session.title) || 'cuộc trò chuyện này'
    const title = full.length > 60 ? full.slice(0, 57).trimEnd() + '…' : full
    setConfirmingDelete(true)
    const ok = await confirm({
      title: `Xóa "${title}"?`,
      description: 'Toàn bộ câu hỏi và câu trả lời của cuộc trò chuyện sẽ bị xóa, không khôi phục được.',
      confirmText: 'Xóa',
      cancelText: 'Hủy',
      tone: 'danger'
    })
    setConfirmingDelete(false)
    if (!ok) return
    setDeletingId(session.id)
    const failed = await remove(session.id)
    setDeletingId(null)
    if (failed) {
      toast.danger(failed)
      return
    }
    toast.success('Đã xóa cuộc trò chuyện')
    if (session.id === sessionId) startNew(true)
  }

  if (unavailable) {
    return (
      <div className='grid h-full place-items-center p-6'>
        <StateView
          kind='offline'
          title='Trợ lý AI chưa sẵn sàng'
          description='Máy chủ chưa bật kết nối tới trợ lý AI. Vui lòng thử lại sau hoặc báo quản trị viên.'
        />
      </div>
    )
  }

  return (
    <div className='app-assistant-page flex h-full min-h-0'>
      <div className='flex min-w-0 flex-1 flex-col'>
        {sessionId && (
          <AssistantConversation
            variant='page'
            toolbar={
              <div className='app-assistant-toolbar'>
                <Popover
                  open={historyOpen}
                  onOpenChange={(open) => {
                    if (!confirmingDelete) setHistoryOpen(open)
                  }}
                  className='app-history-popover'
                  trigger={
                    <Button
                      variant={historyOpen ? 'subtle' : 'ghost'}
                      size='sm'
                      icon='history'
                      aria-label='Mở lịch sử trò chuyện'
                    >
                      Lịch sử
                    </Button>
                  }
                >
                  <SessionList
                    sessions={sessions}
                    activeId={sessionId}
                    hasMore={hasMore}
                    loading={loading}
                    error={error}
                    onSelect={(id) => {
                      freshIds.current.delete(id)
                      if (id === sessionId) setReloadSignal((n) => n + 1)
                      else openSession(id)
                      setHistoryOpen(false)
                    }}
                    onClose={() => setHistoryOpen(false)}
                    onRetry={() => void refresh()}
                    onLoadMore={() => void loadMore()}
                    onDelete={(s) => void deleteSession(s)}
                    deletingId={deletingId}
                  />
                </Popover>
                <IconButton
                  icon='plus'
                  label='Cuộc trò chuyện mới'
                  size='sm'
                  onClick={() => {
                    startNew()
                    setHistoryOpen(false)
                  }}
                />
                <IconButton
                  icon='bulb'
                  label='Trợ lý nhớ gì về tôi'
                  size='sm'
                  onClick={() => setMemorySignal((n) => n + 1)}
                />
              </div>
            }
            sessionId={sessionId}
            loadHistory={!freshIds.current.has(sessionId)}
            reloadSignal={reloadSignal}
            onSent={(id) => freshIds.current.delete(id)}
            onSettled={() => void refresh()}
            onUnavailable={markUnavailable}
            memoryOpenSignal={memorySignal}
            onOpenSession={(id) => openSession(id)}
          />
        )}
      </div>
    </div>
  )
}

export default AssistantPage
