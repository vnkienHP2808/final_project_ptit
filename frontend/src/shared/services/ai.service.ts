import { AxiosError, isAxiosError, type AxiosResponse } from 'axios'
import http from '@/shared/services/http.service'
import { foldVietnamese } from '@/shared/design-system/extra/normalize'
import type {
  ActionCard,
  ChatFeedbackRequest,
  ChatFeedbackResponse,
  WebSearchResponse,
  ChatProduct,
  ChatProductList,
  ChatProgressEvent,
  ChatFile,
  ChatRequest,
  ChatResponse,
  ChatSessionDetail,
  ChatSessionPage,
  ChatStage,
  CompanyProfile,
  MemoryOverview
} from '@/shared/types/ai.type'

// Hợp đồng P0.4: pipeline AI có hạn 55 s, proxy Java chờ 65 s. FE chờ đúng 65 s rồi báo "đang xử lý lâu",
// không tự gửi lại (axios không retry; interceptor 401 chỉ gửi lại sau khi làm mới token, cùng key nên an toàn).
const CHAT_TIMEOUT_MS = 65_000

interface StreamEvent {
  event: string
  data: string
}

/** Các sự kiện SSE đã nhận đủ (kết thúc bằng dòng trống); đoạn cuối chưa đủ thì để lần sau. Dòng ": ping" bị bỏ qua. */
function streamEvents(text: string): StreamEvent[] {
  const events: StreamEvent[] = []
  for (const block of text.split(/\r?\n\r?\n/).slice(0, -1)) {
    let event = 'message'
    let data = ''
    for (const line of block.split(/\r?\n/)) {
      if (line.startsWith('event:')) event = line.slice(6).trim()
      else if (line.startsWith('data:')) data += line.slice(5).trim()
    }
    if (data) events.push({ event, data })
  }
  return events
}

const parseJson = (text: string): unknown => {
  try {
    return JSON.parse(text)
  } catch {
    return text
  }
}

/** Kết quả cuối của stream thành response như POST /ai/chat; sự kiện error thành lỗi axios mang body {code, detail} */
function streamOutcome(response: AxiosResponse<string>): AxiosResponse<ChatResponse> {
  const events = streamEvents(typeof response.data === 'string' ? response.data : '')
  const last = events[events.length - 1]
  if (last?.event === 'result') return { ...response, data: JSON.parse(last.data) as ChatResponse }
  if (last?.event === 'error') {
    throw new AxiosError('AI stream error', 'ERR_BAD_RESPONSE', response.config, response.request, {
      ...response,
      data: parseJson(last.data)
    })
  }
  // Mất kết nối giữa chừng: câu trả lời có thể vẫn được lưu, xử lý như hết giờ (đợi rồi tải lại phiên)
  throw new AxiosError('AI stream ended early', 'ECONNABORTED', response.config, response.request)
}

// Proxy Java: /api/ai/** → AI /ai/**; baseURL của http đã kết thúc bằng /api. Body trả về nguyên, không bọc ApiResponse.
const aiService = {
  /** UUID mới cho mỗi lần bấm gửi (header Idempotency-Key, P0.3) */
  newIdempotencyKey: (): string => crypto.randomUUID(),

  // POST /ai/chat – gửi câu hỏi
  sendChat: (body: ChatRequest, idempotencyKey: string) =>
    http.post<ChatResponse>('/ai/chat', body, {
      timeout: CHAT_TIMEOUT_MS,
      headers: { 'Idempotency-Key': idempotencyKey }
    }),

  /**
   * POST /ai/chat/stream – như sendChat, kèm tiến trình (onProgress) trong lúc chờ: giai đoạn mới và từng dòng
   * mô tả bước vừa làm, theo đúng thứ tự nhận.
   * Đọc dần qua onDownloadProgress của axios để giữ interceptor token. Server chưa có endpoint (404/405) thì gửi
   * POST /ai/chat với cùng key; proxy cũ gom cả stream lại thì vẫn đọc được kết quả, chỉ không có giai đoạn.
   */
  streamChat: async (
    body: ChatRequest,
    idempotencyKey: string,
    onProgress?: (event: ChatProgressEvent) => void
  ): Promise<AxiosResponse<ChatResponse>> => {
    let seen = 0
    const progress = (text: string) => {
      const events = streamEvents(text)
      for (const item of events.slice(seen)) {
        const data = parseJson(item.data) as { stage?: ChatStage; text?: string } | null
        if (item.event === 'progress' && data?.stage) onProgress?.({ type: 'stage', stage: data.stage })
        else if (item.event === 'step' && typeof data?.text === 'string' && data.text)
          onProgress?.({ type: 'step', text: data.text })
        else if (item.event === 'delta' && typeof data?.text === 'string' && data.text)
          onProgress?.({ type: 'delta', text: data.text })
      }
      seen = events.length
    }
    let response: AxiosResponse<string>
    try {
      response = await http.post<string>('/ai/chat/stream', body, {
        timeout: CHAT_TIMEOUT_MS,
        headers: { 'Idempotency-Key': idempotencyKey, Accept: 'text/event-stream' },
        responseType: 'text',
        onDownloadProgress: (event) => {
          const text = (event.event?.target as XMLHttpRequest | undefined)?.responseText
          if (typeof text === 'string') progress(text)
        }
      })
    } catch (error) {
      // responseType text: body lỗi {code, detail} đến dạng chuỗi JSON
      if (isAxiosError(error) && error.response && typeof error.response.data === 'string') {
        error.response.data = parseJson(error.response.data)
      }
      const status = isAxiosError(error) ? error.response?.status : undefined
      if (status === 404 || status === 405) return aiService.sendChat(body, idempotencyKey)
      throw error
    }
    progress(typeof response.data === 'string' ? response.data : '')
    return streamOutcome(response)
  },

  // GET /ai/chat/sessions – danh sách phiên, mới nhất trước; không có total, hết khi items.length < size
  listSessions: (page: number, size = 20) => http.get<ChatSessionPage>('/ai/chat/sessions', { params: { page, size } }),

  // Bộ nhớ theo tài khoản (research 2026-11-17): xem, bật/tắt, sửa, xóa một mục, xóa hết
  getMemory: () => http.get<MemoryOverview>('/ai/chat/memory'),
  setMemoryEnabled: (enabled: boolean) => http.patch<MemoryOverview>('/ai/chat/memory/settings', { enabled }),
  editMemory: (id: string, content: string) =>
    http.patch<MemoryOverview>(`/ai/chat/memory/${encodeURIComponent(id)}`, { content }),
  deleteMemory: (id: string) => http.delete<void>(`/ai/chat/memory/${encodeURIComponent(id)}`),
  clearMemory: () => http.delete<void>('/ai/chat/memory'),

  // GET /ai/chat/company – hồ sơ thuế của công ty cho thanh ngữ cảnh (mọi vai trò)
  getCompany: () => http.get<CompanyProfile>('/ai/chat/company'),

  // GET /ai/chat/{session_id} – toàn bộ tin nhắn của một phiên
  getSession: (sessionId: string) => http.get<ChatSessionDetail>(`/ai/chat/${encodeURIComponent(sessionId)}`),

  // DELETE /ai/chat/{session_id} – chủ phiên xóa cuộc trò chuyện (404 không có, 403 phiên người khác, 409 đang trả lời)
  deleteSession: (sessionId: string) => http.delete<void>(`/ai/chat/${encodeURIComponent(sessionId)}`),

  // POST /ai/chat/{session_id}/messages/{message_id}/feedback – đúng/sai
  sendFeedback: (sessionId: string, messageId: string, body: ChatFeedbackRequest) =>
    http.post<ChatFeedbackResponse>(
      `/ai/chat/${encodeURIComponent(sessionId)}/messages/${encodeURIComponent(messageId)}/feedback`,
      body
    ),

  // POST /ai/chat/{session_id}/messages/{message_id}/web-search – "Tìm thêm trên web" dưới câu trả lời kho thiếu;
  // gọi lại trả kết quả đã lưu, không tìm lần nữa
  searchWeb: (sessionId: string, messageId: string) =>
    http.post<WebSearchResponse>(
      `/ai/chat/${encodeURIComponent(sessionId)}/messages/${encodeURIComponent(messageId)}/web-search`
    ),

  // GET /ai/chat/products – tối đa 100 sản phẩm, endpoint không có tham số tìm kiếm nên lọc ở FE theo tên/SKU
  listProducts: async (q: string): Promise<ChatProduct[]> => {
    const { data } = await http.get<ChatProductList>('/ai/chat/products')
    const needle = foldVietnamese(q.trim())
    if (!needle) return data.items
    return data.items.filter(
      (p) => foldVietnamese(p.name).includes(needle) || p.variants.some((v) => foldVietnamese(v.sku).includes(needle))
    )
  },

  /** POST /ai/chat/{session_id}/files – AI đọc file thành chữ một lần (ảnh, PDF scan có thể mất 10–35 s) */
  uploadChatFile: (sessionId: string, file: File) => {
    const form = new FormData()
    form.append('file', file)
    return http.post<ChatFile>(`/ai/chat/${encodeURIComponent(sessionId)}/files`, form, {
      headers: { 'Content-Type': undefined },
      timeout: CHAT_TIMEOUT_MS
    })
  },
  deleteChatFile: (sessionId: string, fileId: string) =>
    http.delete<void>(`/ai/chat/${encodeURIComponent(sessionId)}/files/${encodeURIComponent(fileId)}`),

  // Hành động có xác nhận: xem và bỏ qua qua proxy; xác nhận/hoàn tác qua route riêng của Java (ghi ERP)
  getAction: (id: string) => http.get<ActionCard>(`/ai/actions/${encodeURIComponent(id)}`),
  dismissAction: (id: string) => http.post<ActionCard>(`/ai/actions/${encodeURIComponent(id)}/dismiss`),
  confirmAction: (id: string) => http.post<ActionCard>(`/ai/actions/${encodeURIComponent(id)}/confirm`),
  undoAction: (id: string) => http.post<ActionCard>(`/ai/actions/${encodeURIComponent(id)}/undo`)
}

export { CHAT_TIMEOUT_MS }
export default aiService
