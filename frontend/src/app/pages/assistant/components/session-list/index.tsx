import { Alert, Button, DateText, IconButton } from '@/shared/design-system'
import type { ChatSessionSummary } from '@/shared/types/ai.type'
import { plainExcerpt } from '../../assistant.util'

interface SessionListProps {
  sessions: ChatSessionSummary[]
  activeId: string | null
  hasMore: boolean
  loading: boolean
  error: string | null
  onSelect: (id: string) => void
  onNew: () => void
  onLoadMore: () => void
  /** Bấm nút xóa của một phiên (trang hỏi xác nhận rồi mới xóa) */
  onDelete?: (session: ChatSessionSummary) => void
  /** Phiên đang xóa: khóa nút xóa của phiên đó */
  deletingId?: string | null
  /** Mở hộp "Trợ lý nhớ gì về tôi" */
  onOpenMemory?: () => void
}

/** Thanh trái của trang Trợ lý: nút cuộc trò chuyện mới và lịch sử phiên (mới nhất trước) */
const SessionList = ({
  sessions,
  activeId,
  hasMore,
  loading,
  error,
  onSelect,
  onNew,
  onLoadMore,
  onDelete,
  deletingId,
  onOpenMemory
}: SessionListProps) => (
  <aside
    className='bg-surface-card border-border-default flex w-[280px] shrink-0 flex-col border-r'
    aria-label='Lịch sử trò chuyện'
  >
    <div className='border-border-subtle border-b p-3.5'>
      <Button variant='primary' icon='plus' block onClick={onNew}>
        Cuộc trò chuyện mới
      </Button>
      {onOpenMemory && (
        <Button variant='ghost' size='sm' icon='bulb' block className='mt-2' onClick={onOpenMemory}>
          Trợ lý nhớ gì về tôi
        </Button>
      )}
    </div>
    <div className='flex min-h-0 flex-1 flex-col gap-0.5 overflow-auto px-2.5 py-3'>
      <div className='sb-sidebar__group text-text-muted px-2 pt-1 pb-2'>Lịch sử</div>
      {error && <Alert tone='danger'>{error}</Alert>}
      {!error && !loading && sessions.length === 0 && (
        <p className='text-text-muted px-2 text-xs'>Chưa có cuộc trò chuyện nào.</p>
      )}
      {sessions.map((s) => {
        const active = s.id === activeId
        const title = plainExcerpt(s.title) || 'Cuộc trò chuyện chưa có tiêu đề'
        const excerpt = plainExcerpt(s.last_message_excerpt)
        return (
          // Nút chọn và nút xóa là hai nút cạnh nhau (không lồng nút); nút xóa hiện khi rê chuột hoặc focus
          <div key={s.id} className='group relative'>
            <button
              type='button'
              aria-current={active ? 'true' : undefined}
              onClick={() => onSelect(s.id)}
              className={
                'flex w-full cursor-pointer flex-col gap-[3px] rounded-lg border-0 py-[9px] pr-9 pl-2.5 text-left ' +
                (active ? 'bg-[var(--ai-surface-strong)]' : 'bg-transparent hover:bg-[var(--surface-subtle)]')
              }
            >
              <span className='text-text-strong truncate text-[13px] leading-snug font-medium'>{title}</span>
              {excerpt && <span className='text-text-secondary line-clamp-2 text-xs'>{excerpt}</span>}
              <span className='text-text-muted text-[11px]'>
                <DateText value={s.updated_at} mode='relative' />
              </span>
            </button>
            {onDelete && (
              <IconButton
                icon='delete'
                label={`Xóa cuộc trò chuyện "${title}"`}
                size='sm'
                variant='danger-ghost'
                tooltip={false}
                loading={deletingId === s.id}
                disabled={Boolean(deletingId)}
                onClick={() => onDelete(s)}
                className='absolute top-2 right-1.5 opacity-0 transition-opacity group-focus-within:opacity-100 group-hover:opacity-100 focus-visible:opacity-100'
              />
            )}
          </div>
        )
      })}
      {hasMore && (
        <div className='px-2 pt-2'>
          <Button size='sm' variant='ghost' block loading={loading} onClick={onLoadMore}>
            Tải thêm
          </Button>
        </div>
      )}
    </div>
  </aside>
)

export default SessionList
