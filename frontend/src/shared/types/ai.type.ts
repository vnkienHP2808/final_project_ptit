// Kiểu dữ liệu của AI service, chép đúng tên trường snake_case trong
// AI_service/docs/integration/PLATFORM_API_CONTRACT.md (P0.7, P1). Proxy Java /api/ai/** chuyển nguyên body,
// không bọc ApiResponse.

/** P0.7: body lỗi chung. `detail` là chuỗi, hoặc mảng lỗi FastAPI khi 422 do kiểm schema */
interface AiErrorBody {
  code: string
  detail?: string | Array<Record<string, unknown>>
  [extra: string]: unknown
}

interface ChatCompanyContext {
  business_type?: string | null
  tax_method?: string | null
  industry?: string | null
}

interface ChatRequest {
  session_id: string
  question: string
  company_context?: ChatCompanyContext
  /** Tối đa 3 id sản phẩm, số nguyên > 0 */
  product_ids?: number[]
  /** YYYY-MM-DD; bỏ trống = hôm nay */
  as_of_date?: string | null
}

interface Citation {
  chunk_id: string
  document_number: string | null
  structure_path: string | null
  quote: string
  /** C1, C2… khớp nhãn [C1] trong answer; nhiều phần tử có thể cùng nhãn */
  label: string | null
}

interface ClarificationOption {
  /** Gửi lại như một câu hỏi mới khi người dùng bấm */
  choice: string
  rate: string | null
  /** Nhãn trích dẫn liên quan (vd. C1), không phải chữ hiển thị */
  label: string
}

type ChatStatus = 'answered' | 'needs_clarification' | 'insufficient_evidence' | 'out_of_scope' | 'error'

interface ProductRef {
  id: number
  name: string
  skus: string[]
}

interface ProductResolution {
  status: 'matched' | 'ambiguous'
  matched_by: 'sku' | 'name' | 'partial' | 'selection' | 'follow_up'
  products: ProductRef[]
  candidates: ProductRef[]
  more_candidates?: boolean
}

interface ChatResponse {
  session_id: string
  message_id: string
  answer: string
  citations: Citation[]
  confidence: number
  needs_expert: boolean
  clarification: string | null
  clarification_options: ClarificationOption[] | null
  caveats: string[]
  status: ChatStatus
  error_code: string | null
  citation_check: Record<string, unknown> | null
  intent: string
  trace_id: string
  product_resolution: ProductResolution | null
}

interface ChatSessionSummary {
  id: string
  title: string | null
  status: string
  updated_at: string
  last_message_excerpt: string | null
}

interface ChatSessionPage {
  items: ChatSessionSummary[]
  page: number
  size: number
}

interface ChatHistoryMessage {
  message_id: string
  role: 'user' | 'assistant' | 'expert'
  content: string
  intent: string | null
  confidence: number | null
  needs_expert: boolean | null
  clarification: string | null
  caveats: string[]
  reviewed_by: number | null
  reviewed_at: string | null
  review_status: 'unreviewed' | 'pending' | 'approved' | 'rejected' | null
  review_reason: string | null
  reply_to_message_id: string | null
  is_correct: boolean | null
  feedback_note: string | null
  citations: Citation[]
  created_at: string
  product_resolution?: ProductResolution
}

interface ChatSessionDetail {
  session_id: string
  title: string | null
  status: string
  messages: ChatHistoryMessage[]
}

interface ChatFeedbackRequest {
  is_correct: boolean
  note?: string | null
}

interface ChatFeedbackResponse {
  message_id: string
  is_correct: boolean
  status: string
}

interface ChatProductVariant {
  id: number
  sku: string
  variant_name: string
}

interface ChatProduct {
  id: number
  name: string
  description: string | null
  category_id: number | null
  category: string | null
  tax_category_id: number
  tax_code: string
  /** DECIMAL(5,2) theo phần trăm, dạng chuỗi: "5.00" = 5% */
  rate: string
  tax_type: string
  treatment: string
  effective_from: string
  effective_to: string | null
  /** Không phải ISO-8601: "2026-10-20 08:00:00.123456" */
  updated_at: string
  variants: ChatProductVariant[]
}

interface ChatProductList {
  items: ChatProduct[]
}

/** POST /ai/chat/stream – giai đoạn AI đang làm, gửi khi bắt đầu giai đoạn đó */
type ChatStage = 'understanding' | 'searching' | 'drafting' | 'checking' | 'revising' | 'replying'

/** POST /ai/chat/stream – một sự kiện tiến trình: giai đoạn mới, hoặc một dòng mô tả việc vừa làm (code AI viết từ
 * kết quả từng bước, không phải bản nháp câu trả lời) thuộc giai đoạn gần nhất */
type ChatProgressEvent = { type: 'stage'; stage: ChatStage } | { type: 'step'; text: string }

export type {
  AiErrorBody,
  ChatStage,
  ChatProgressEvent,
  ChatCompanyContext,
  ChatRequest,
  Citation,
  ClarificationOption,
  ChatStatus,
  ProductRef,
  ProductResolution,
  ChatResponse,
  ChatSessionSummary,
  ChatSessionPage,
  ChatHistoryMessage,
  ChatSessionDetail,
  ChatFeedbackRequest,
  ChatFeedbackResponse,
  ChatProductVariant,
  ChatProduct,
  ChatProductList
}
