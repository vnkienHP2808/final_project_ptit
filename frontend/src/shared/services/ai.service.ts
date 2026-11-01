import http from '@/shared/services/http.service'
import { foldVietnamese } from '@/shared/design-system/extra/normalize'
import type {
  ChatFeedbackRequest,
  ChatFeedbackResponse,
  ChatProduct,
  ChatProductList,
  ChatRequest,
  ChatResponse,
  ChatSessionDetail,
  ChatSessionPage
} from '@/shared/types/ai.type'

// Hợp đồng P0.4: pipeline AI có hạn 55 s, proxy Java chờ 65 s. FE chờ đúng 65 s rồi báo "đang xử lý lâu",
// không tự gửi lại (axios không retry; interceptor 401 chỉ gửi lại sau khi làm mới token, cùng key nên an toàn).
const CHAT_TIMEOUT_MS = 65_000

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

  // GET /ai/chat/sessions – danh sách phiên, mới nhất trước; không có total, hết khi items.length < size
  listSessions: (page: number, size = 20) => http.get<ChatSessionPage>('/ai/chat/sessions', { params: { page, size } }),

  // GET /ai/chat/{session_id} – toàn bộ tin nhắn của một phiên
  getSession: (sessionId: string) => http.get<ChatSessionDetail>(`/ai/chat/${encodeURIComponent(sessionId)}`),

  // POST /ai/chat/{session_id}/messages/{message_id}/feedback – đúng/sai
  sendFeedback: (sessionId: string, messageId: string, body: ChatFeedbackRequest) =>
    http.post<ChatFeedbackResponse>(
      `/ai/chat/${encodeURIComponent(sessionId)}/messages/${encodeURIComponent(messageId)}/feedback`,
      body
    ),

  // GET /ai/chat/products – tối đa 100 sản phẩm, endpoint không có tham số tìm kiếm nên lọc ở FE theo tên/SKU
  listProducts: async (q: string): Promise<ChatProduct[]> => {
    const { data } = await http.get<ChatProductList>('/ai/chat/products')
    const needle = foldVietnamese(q.trim())
    if (!needle) return data.items
    return data.items.filter(
      (p) => foldVietnamese(p.name).includes(needle) || p.variants.some((v) => foldVietnamese(v.sku).includes(needle))
    )
  }
}

export { CHAT_TIMEOUT_MS }
export default aiService
