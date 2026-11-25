import { useMemo, useState } from 'react'
import { Alert, Button, DateText, IconButton, SearchInput, Spinner, foldVietnamese } from '@/shared/design-system'
import type { ChatSessionSummary } from '@/shared/types/ai.type'
import { plainExcerpt } from '../../assistant.util'

interface SessionListProps {
  sessions: ChatSessionSummary[]
  activeId: string | null
  hasMore: boolean
  loading: boolean
  error: string | null
  onSelect: (id: string) => void
  onLoadMore: () => void
  onRetry: () => void
  onClose: () => void
  onDelete?: (session: ChatSessionSummary) => void
  deletingId?: string | null
}

/** Bảng lịch sử nổi; chỉ lọc các phiên đã tải, giữ nguyên phân trang và thao tác trên server. */
const SessionList = ({
  sessions,
  activeId,
  hasMore,
  loading,
  error,
  onSelect,
  onLoadMore,
  onRetry,
  onClose,
  onDelete,
  deletingId
}: SessionListProps) => {
  const [query, setQuery] = useState('')
  const visible = useMemo(() => {
    const needle = foldVietnamese(query.trim())
    return sessions.filter((s) =>
      foldVietnamese(plainExcerpt(s.title) + ' ' + plainExcerpt(s.last_message_excerpt)).includes(needle)
    )
  }, [sessions, query])

  return (
    <aside className='app-history' aria-label='Lịch sử trò chuyện'>
      <div className='app-history__head'>
        <h2>Lịch sử trò chuyện</h2>
        <IconButton icon='close' label='Đóng lịch sử' tooltip={false} onClick={onClose} />
      </div>
      <div className='app-history__search'>
        <SearchInput
          size='sm'
          value={query}
          onChange={setQuery}
          placeholder='Tìm trong lịch sử…'
          aria-label='Tìm trong lịch sử'
        />
      </div>
      <div className='app-history__list' aria-busy={loading}>
        {error && (
          <Alert
            tone='danger'
            actions={
              <Button size='sm' onClick={onRetry}>
                Thử lại
              </Button>
            }
          >
            {error}
          </Alert>
        )}
        {!error && !loading && visible.length === 0 && (
          <p className='app-history__empty'>
            {query.trim() ? 'Không có cuộc trò chuyện khớp trong lịch sử đã tải.' : 'Chưa có cuộc trò chuyện nào.'}
          </p>
        )}
        {visible.map((s) => {
          const active = s.id === activeId
          const title = plainExcerpt(s.title) || 'Cuộc trò chuyện chưa có tiêu đề'
          const excerpt = plainExcerpt(s.last_message_excerpt)
          return (
            <div key={s.id} className={'app-history__row' + (active ? ' app-history__row--active' : '')}>
              <button
                type='button'
                aria-current={active ? 'true' : undefined}
                onClick={() => onSelect(s.id)}
                className='app-history__select'
              >
                <span className='app-history__title'>{title}</span>
                {excerpt && <span className='app-history__excerpt'>{excerpt}</span>}
                <span className='app-history__date'>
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
                  className='app-history__delete'
                />
              )}
            </div>
          )
        })}
        {loading && (
          <div className='app-history__loading'>
            <Spinner size={14} label='Đang tải lịch sử' /> Đang tải lịch sử…
          </div>
        )}
        {hasMore && (
          <div className='app-history__more'>
            {query.trim() && (
              <p>Tìm trong {sessions.length} cuộc trò chuyện đã tải. Tải thêm để tìm các phiên cũ hơn.</p>
            )}
            <Button size='sm' variant='ghost' block loading={loading} onClick={onLoadMore}>
              Tải thêm
            </Button>
          </div>
        )}
      </div>
    </aside>
  )
}

export default SessionList
