import { useCallback, useEffect, useRef, useState } from 'react'
import aiService from '@/shared/services/ai.service'
import { AI_PROXY_MISSING_MESSAGE, describeAiError } from '@/shared/services/ai-errors'
import type { ChatSessionDetail, ChatStage } from '@/shared/types/ai.type'
import type { NoticeTurn, ThinkingTrace, ThreadItem } from '../assistant.type'
import {
  addProgress,
  clock,
  finishTrace,
  historyToThread,
  nextLocalKey,
  responseToTurn,
  worthShowing
} from '../assistant.util'

/** Hết giờ chờ (65 s hoặc 504): đợi 5 s rồi tải lại phiên để lấy câu trả lời nếu AI đã lưu */
const TIMEOUT_RELOAD_DELAY_MS = 5_000

const SLOW_TEXT = 'Câu hỏi đang được xử lý lâu hơn bình thường'
const STILL_WAITING_TEXT =
  'Chưa có câu trả lời cho câu hỏi vừa gửi. Anh/chị có thể chọn lại cuộc trò chuyện này sau ít phút.'

interface UseAssistantChatOptions {
  sessionId: string
  /** false: phiên vừa tạo ở FE, chưa có gì để tải */
  loadHistory: boolean
  productIds: number[]
  /** Tăng lên thì tải lại phiên đang mở (vd. bấm lại phiên đang mở trong danh sách lịch sử) */
  reloadSignal?: number
  /** Ngay khi một câu hỏi được gửi đi: từ đây phiên có thể đã có trên server */
  onSent?: (sessionId: string) => void
  /** Một câu hỏi vừa kết thúc (có trả lời hoặc đã tải lại): làm mới danh sách phiên */
  onSettled?: () => void
  /** Backend chưa có proxy /api/ai/**. Không truyền thì hiện "Trợ lý AI chưa sẵn sàng" ngay trong luồng */
  onUnavailable?: () => void
  /** Trò chuyện tạm: không dùng và không tạo bộ nhớ (use_memory = false) */
  temporary?: boolean
  /** File đã đọc xong của cuộc trò chuyện: mỗi câu hỏi gửi kèm (spec AI 2026-11-30-chat-file-attachments) */
  fileIds?: string[]
  /** Tên các file đó, ghi nhỏ dưới câu hỏi */
  fileNames?: string[]
  /** Lịch sử vừa tải (để dựng chip file của cuộc cũ) */
  onHistory?: (detail: ChatSessionDetail) => void
  /** AI báo attachment_not_found: có file đã mất, nơi dùng tải lại danh sách file */
  onFilesStale?: () => void
}

interface SendOptions {
  /** Ghi đè product_ids của lần gửi này (vd. vừa chọn một sản phẩm trong candidates) */
  productIds?: number[]
}

const notice = (tone: NoticeTurn['tone'], text: string): NoticeTurn => ({
  kind: 'notice',
  key: nextLocalKey('notice'),
  tone,
  text
})

const sameText = (a: string, b: string) => a.trim() === b.trim()

/**
 * Lần tải lại sau khi hết giờ có câu trả lời cho câu vừa gửi chưa.
 * Câu vừa gửi là lần thứ n câu này xuất hiện trong luồng đang hiện (người dùng có thể hỏi lại đúng câu cũ):
 * chỉ coi là đã trả lời khi lịch sử có lần thứ n của câu đó và ngay sau nó là tin của trợ lý hoặc chuyên gia.
 */
function answeredInHistory(history: ThreadItem[], current: ThreadItem[], question: string) {
  const nth = current.filter((it) => it.kind === 'user' && sameText(it.text, question)).length
  let seen = 0
  for (let i = 0; i < history.length; i++) {
    const it = history[i]
    if (it.kind !== 'user' || !sameText(it.text, question)) continue
    seen += 1
    if (seen === nth) return history[i + 1]?.kind === 'assistant'
  }
  return false
}

/**
 * Lõi hội thoại dùng chung cho trang Trợ lý và panel phải.
 * - Mỗi lần gửi một Idempotency-Key mới; không bao giờ tự gửi lại.
 * - Đang chờ thì khóa gửi (cả nút lựa chọn của ClarificationCard).
 */
export function useAssistantChat({
  sessionId,
  loadHistory,
  productIds,
  reloadSignal = 0,
  onSent,
  onSettled,
  onUnavailable,
  temporary = false,
  fileIds = [],
  fileNames = [],
  onHistory,
  onFilesStale
}: UseAssistantChatOptions) {
  const temporaryRef = useRef(temporary)
  temporaryRef.current = temporary
  const filesRef = useRef({ ids: fileIds, names: fileNames })
  filesRef.current = { ids: fileIds, names: fileNames }
  const [items, setItems] = useState<ThreadItem[]>([])
  const [busy, setBusy] = useState(false)
  /** Giai đoạn AI đang làm cho câu đang chờ (POST /ai/chat/stream); null khi chưa có hoặc không chờ */
  const [stage, setStage] = useState<ChatStage | null>(null)
  /** Các bước AI báo về cho câu đang chờ (khối "Đang suy nghĩ…"); null khi không chờ */
  const [thinking, setThinking] = useState<ThinkingTrace | null>(null)
  const thinkingRef = useRef<ThinkingTrace | null>(null)
  /** Chữ câu xã giao AI đang gửi dần (sự kiện delta), hiện ngay như Claude/ChatGPT; rỗng khi không có */
  const [liveAnswer, setLiveAnswer] = useState('')
  const liveRef = useRef('')
  const [loading, setLoading] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [feedbackPending, setFeedbackPending] = useState<string | null>(null)
  const [webSearchPending, setWebSearchPending] = useState<string | null>(null)

  // Ref để chặn gửi hai lần trong cùng một lượt render và bỏ kết quả của phiên cũ khi người dùng đã chuyển phiên
  const busyRef = useRef(false)
  const sessionRef = useRef(sessionId)
  const reloadTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)
  const callbacks = useRef({ onSent, onSettled, onUnavailable, onHistory, onFilesStale })
  callbacks.current = { onSent, onSettled, onUnavailable, onHistory, onFilesStale }
  // Chỉ đọc lúc đổi phiên: phiên vừa tạo được hỏi xong vẫn giữ nguyên luồng, không tải lại
  const loadHistoryRef = useRef(loadHistory)
  loadHistoryRef.current = loadHistory

  const setBusyBoth = (value: boolean) => {
    busyRef.current = value
    setBusy(value)
    setStage(null)
    thinkingRef.current = value ? { startedAt: Date.now(), stages: [] } : null
    setThinking(thinkingRef.current)
    liveRef.current = ''
    setLiveAnswer('')
  }

  const load = useCallback(async (sid: string) => {
    setLoading(true)
    setLoadError(null)
    try {
      const { data } = await aiService.getSession(sid)
      if (sessionRef.current === sid) {
        setItems(historyToThread(data))
        callbacks.current.onHistory?.(data)
      }
    } catch (error) {
      if (sessionRef.current !== sid) return
      const info = describeAiError(error)
      // Phiên chưa có câu hỏi nào (vd. F5 trước khi gửi) thì AI trả 404 not_found: coi là cuộc trò chuyện trống
      if (info.kind === 'not_found') setItems([])
      else if (info.kind === 'proxy_missing' && callbacks.current.onUnavailable) callbacks.current.onUnavailable()
      else setLoadError(info.kind === 'proxy_missing' ? AI_PROXY_MISSING_MESSAGE : info.message)
    } finally {
      if (sessionRef.current === sid) setLoading(false)
    }
  }, [])

  useEffect(() => {
    sessionRef.current = sessionId
    clearTimeout(reloadTimer.current)
    setItems([])
    setBusyBoth(false)
    setLoadError(null)
    if (loadHistoryRef.current) void load(sessionId)
    return () => clearTimeout(reloadTimer.current)
  }, [sessionId, load])

  // Tải lại phiên đang mở theo yêu cầu. Đang chờ câu trả lời thì bỏ qua để không xóa câu hỏi đang chờ
  useEffect(() => {
    if (reloadSignal > 0 && !busyRef.current) void load(sessionRef.current)
  }, [reloadSignal, load])

  const pushItem = (sid: string, item: ThreadItem) => {
    if (sessionRef.current === sid) setItems((list) => [...list, item])
  }

  /** Backend chưa có proxy: báo cho nơi dùng nếu có, không thì hiện ngay trong luồng (không im lặng) */
  const proxyMissing = (sid: string) => {
    if (callbacks.current.onUnavailable) callbacks.current.onUnavailable()
    else pushItem(sid, notice('error', AI_PROXY_MISSING_MESSAGE))
  }

  const reloadAfterTimeout = (sid: string, question: string) => {
    reloadTimer.current = setTimeout(async () => {
      try {
        const { data } = await aiService.getSession(sid)
        if (sessionRef.current !== sid) return
        const thread = historyToThread(data)
        // Chưa có câu trả lời cho đúng câu vừa gửi: giữ nguyên các tin đang hiện (cả câu hỏi đang chờ), chỉ thêm ghi chú
        setItems((current) =>
          answeredInHistory(thread, current, question) ? thread : [...current, notice('info', STILL_WAITING_TEXT)]
        )
      } catch (error) {
        const info = describeAiError(error)
        // 404 not_found: AI chưa lưu phiên (câu hỏi đầu tiên vẫn đang xử lý), xử lý như chưa có câu trả lời
        if (info.kind === 'not_found') pushItem(sid, notice('info', STILL_WAITING_TEXT))
        else if (info.kind === 'proxy_missing') proxyMissing(sid)
        else pushItem(sid, notice('error', info.message))
      } finally {
        if (sessionRef.current === sid) {
          setBusyBoth(false)
          callbacks.current.onSettled?.()
        }
      }
    }, TIMEOUT_RELOAD_DELAY_MS)
  }

  const send = async (question: string, options: SendOptions = {}) => {
    const text = question.trim()
    if (!text || busyRef.current) return
    const sid = sessionId
    const { ids: fileIdsNow, names: fileNamesNow } = filesRef.current
    setBusyBoth(true)
    pushItem(sid, {
      kind: 'user',
      key: nextLocalKey('user'),
      text,
      time: clock(new Date()),
      ...(fileNamesNow.length ? { files: fileNamesNow } : {})
    })
    callbacks.current.onSent?.(sid)
    let waitForReload = false
    try {
      const { data } = await aiService.streamChat(
        {
          session_id: sid,
          question: text,
          // Hồ sơ công ty AI đọc từ ERP; không gửi ngữ cảnh theo từng người nữa (spec 2026-11-17-company-profile-design)
          company_context: {},
          product_ids: options.productIds ?? productIds,
          ...(temporaryRef.current ? { use_memory: false } : {}),
          ...(fileIdsNow.length ? { file_ids: fileIdsNow } : {})
        },
        aiService.newIdempotencyKey(),
        (event) => {
          if (sessionRef.current !== sid || !busyRef.current || !thinkingRef.current) return
          if (event.type === 'delta') {
            liveRef.current += event.text
            setLiveAnswer(liveRef.current)
            return
          }
          if (event.type === 'stage') setStage(event.stage)
          thinkingRef.current = addProgress(thinkingRef.current, event, Date.now())
          setThinking(thinkingRef.current)
        }
      )
      const trace = thinkingRef.current
      // Câu trả lời đến qua stream hiện dần như đang viết; chữ đã gửi dần (delta) thì đã hiện đủ, không hiện lại.
      // Khối suy nghĩ chỉ khi AI đã tra cứu.
      const streamed = liveRef.current.length > 0
      pushItem(sid, {
        ...responseToTurn(data),
        ...(trace?.stages.length && !streamed ? { reveal: true } : {}),
        ...(worthShowing(trace) ? { thinking: finishTrace(trace, Date.now()) } : {})
      })
      callbacks.current.onSettled?.()
    } catch (error) {
      const info = describeAiError(error)
      if (info.kind === 'timeout') {
        pushItem(sid, notice('slow', SLOW_TEXT))
        waitForReload = true
        reloadAfterTimeout(sid, text)
      } else if (info.kind === 'proxy_missing') {
        proxyMissing(sid)
      } else {
        // một file vừa bị gỡ ở thẻ khác: nơi dùng tải lại danh sách file để bỏ chip đã mất
        if (info.code === 'attachment_not_found') callbacks.current.onFilesStale?.()
        const tone = info.kind === 'in_progress' || info.kind === 'busy' ? 'info' : 'error'
        pushItem(sid, notice(tone, info.message))
      }
    } finally {
      // Hết giờ: vẫn khóa ô gửi đến khi tải lại xong để không đụng khóa phiên (409 session_busy)
      if (!waitForReload && sessionRef.current === sid) setBusyBoth(false)
    }
  }

  /** Trả về thông báo lỗi (tiếng Việt) nếu gửi phản hồi thất bại */
  const sendFeedback = async (messageId: string, isCorrect: boolean, note?: string): Promise<string | null> => {
    const sid = sessionId
    setFeedbackPending(messageId)
    try {
      const { data } = await aiService.sendFeedback(sid, messageId, {
        is_correct: isCorrect,
        ...(note?.trim() ? { note: note.trim() } : {})
      })
      if (sessionRef.current === sid) {
        setItems((list) =>
          list.map((it) =>
            it.kind === 'assistant' && it.messageId === messageId ? { ...it, isCorrect: data.is_correct } : it
          )
        )
      }
      return null
    } catch (error) {
      return describeAiError(error).message
    } finally {
      setFeedbackPending(null)
    }
  }

  /**
   * "Tìm thêm trên web" dưới một câu trả lời: gắn kết quả vào câu đó và ẩn nút. Trả về số kết quả, hoặc thông báo lỗi
   * (tiếng Việt).
   */
  const searchWeb = async (messageId: string): Promise<{ found: number } | { error: string }> => {
    const sid = sessionId
    setWebSearchPending(messageId)
    try {
      const { data } = await aiService.searchWeb(sid, messageId)
      if (sessionRef.current === sid) {
        setItems((list) =>
          list.map((it) =>
            it.kind === 'assistant' && it.messageId === messageId
              ? { ...it, webSources: data.web_sources, webSearchAvailable: false }
              : it
          )
        )
      }
      return { found: data.web_sources.length }
    } catch (error) {
      return { error: describeAiError(error).message }
    } finally {
      setWebSearchPending(null)
    }
  }

  return {
    items,
    busy,
    stage,
    thinking,
    liveAnswer,
    loading,
    loadError,
    feedbackPending,
    webSearchPending,
    send,
    sendFeedback,
    searchWeb,
    reload: () => load(sessionId)
  }
}

export { TIMEOUT_RELOAD_DELAY_MS, STILL_WAITING_TEXT }
