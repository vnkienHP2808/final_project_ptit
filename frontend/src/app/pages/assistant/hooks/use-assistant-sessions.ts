import { useCallback, useEffect, useRef, useState } from 'react'
import aiService from '@/shared/services/ai.service'
import { describeAiError } from '@/shared/services/ai-errors'
import type { ChatSessionSummary } from '@/shared/types/ai.type'
import { importCardStore } from './import-card-store'

const SESSION_PAGE_SIZE = 20

/**
 * Danh sách phiên cho thanh lịch sử. API không có total: trang trả về ít hơn `size` là hết.
 * `refresh()` tải lại trang đầu (sau mỗi câu hỏi, phiên vừa hỏi lên đầu danh sách).
 */
export function useAssistantSessions(onUnavailable: () => void) {
  const [sessions, setSessions] = useState<ChatSessionSummary[]>([])
  const [page, setPage] = useState(1)
  const [hasMore, setHasMore] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const unavailableRef = useRef(onUnavailable)
  unavailableRef.current = onUnavailable

  const fetchPage = useCallback(async (target: number) => {
    setLoading(true)
    setError(null)
    try {
      const { data } = await aiService.listSessions(target, SESSION_PAGE_SIZE)
      // A misrouted SPA request can return HTML with HTTP 200. Validate before
      // scheduling the state update so rendering never receives undefined.
      if (!Array.isArray(data?.items)) throw new Error('Invalid chat session response')
      const items = data.items
      setSessions((list) => {
        if (target === 1) return items
        const seen = new Set(list.map((s) => s.id))
        return [...list, ...items.filter((s) => !seen.has(s.id))]
      })
      setPage(target)
      setHasMore(items.length >= SESSION_PAGE_SIZE)
    } catch (e) {
      const info = describeAiError(e)
      if (info.kind === 'proxy_missing') unavailableRef.current()
      else setError(info.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void fetchPage(1)
  }, [fetchPage])

  /** Xóa phiên trên server rồi bỏ khỏi danh sách; trả về câu báo lỗi, hoặc null khi đã xóa */
  const remove = useCallback(async (id: string): Promise<string | null> => {
    try {
      await aiService.deleteSession(id)
      setSessions((list) => list.filter((s) => s.id !== id))
      importCardStore.remove(id)
      return null
    } catch (e) {
      return describeAiError(e).message
    }
  }, [])

  return {
    remove,
    sessions,
    hasMore,
    loading,
    error,
    loadMore: () => fetchPage(page + 1),
    refresh: () => fetchPage(1)
  }
}

export { SESSION_PAGE_SIZE }
