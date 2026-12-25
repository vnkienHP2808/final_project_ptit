// Kiểu dữ liệu của AI service, chép đúng tên trường snake_case trong
// AI_service/docs/integration/PLATFORM_API_CONTRACT.md (P0.7, P1). Proxy Java /api/ai/** chuyển nguyên body,
// không bọc ApiResponse.

/** P0.7: body lỗi chung. `detail` là chuỗi, hoặc mảng lỗi FastAPI khi 422 do kiểm schema */
interface AiErrorBody {
  code: string
  detail?: string | Array<Record<string, unknown>>
  [extra: string]: unknown
}

/** GET /ai/chat/company: hồ sơ thuế của công ty (mọi vai trò đọc được; chủ doanh nghiệp sửa ở trang Doanh nghiệp) */
interface CompanyProfile {
  business_type: 'UNKNOWN' | 'COMPANY' | 'SOLE_PROPRIETOR' | 'HOUSEHOLD'
  business_type_label: string | null
  vat_method: 'UNKNOWN' | 'DEDUCTION' | 'DIRECT'
  vat_method_label: string | null
  industry: string | null
  /** Đã có loại hình và ngành nghề */
  configured: boolean
}

/** Cách trợ lý xưng hô với một tài khoản (research 2026-11-17): user = gọi người dùng, self = tự xưng */
interface MemoryAddress {
  user: string
  self: string
}

interface MemoryItem {
  id: string
  kind: 'address' | 'preference' | 'fact' | 'correction' | 'habit'
  content: string
  quote: string | null
  /** Chủ đề trên trang bộ nhớ (Xưng hô, Cách muốn được trả lời, Vai trò và công việc, Chủ đề hay hỏi, Góp ý đã sửa) */
  topic?: string
  /** Thói quen: số câu hỏi và số cuộc trò chuyện chứng minh */
  evidence?: { count?: number; sessions?: number }
  created_at: string
  updated_at: string
}

/** GET /ai/chat/memory: "Trợ lý nhớ gì về tôi" */
interface MemoryOverview {
  enabled: boolean
  address: MemoryAddress
  items: MemoryItem[]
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
  /** false: trò chuyện tạm, không dùng và không tạo bộ nhớ */
  use_memory?: boolean
  /** File đã đính kèm vào phiên (tối đa 3), POST /ai/chat/{session_id}/files */
  file_ids?: string[]
}

/** File đính kèm để hỏi (spec AI 2026-11-30-chat-file-attachments §2.1): AI giữ chữ đọc được, không trả lại chữ đó */
interface ChatFile {
  id: string
  name: string
  kind: 'text' | 'sheet' | 'image' | 'scan'
  /** Số trang PDF/scan hoặc số trang tính; null với .txt, .md, .docx, CSV */
  pages: number | null
  chars: number
  created_at: string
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

/** Kết quả web cạnh câu trả lời (spec 2026-11-20-web-search §4.4): nguồn tham khảo chưa đối chiếu, không phải căn cứ */
interface WebSource {
  label: string
  title: string
  url: string
  domain: string
  /** secondary: trang tổng hợp (thuvienphapluat, luatvietnam…) */
  kind: 'official' | 'secondary'
  /** Số hiệu văn bản trang web nhắc tới; in_corpus null: không tra được kho */
  documents: { number: string; in_corpus: boolean | null }[]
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
  /** Bộ nhớ của lượt này (research 2026-11-17-memory-v2): điều vừa ghi nhớ/quên và ký ức đã dùng */
  memory?: ChatMemory | null
  /** Có khi trợ lý tìm trên các trang được phép vì kho thiếu */
  web_sources?: WebSource[] | null
  /** Câu trả lời có phần "Nguồn trong kho chưa có" và tìm web đang bật: hiện nút "Tìm thêm trên web" */
  web_search_available?: boolean
  /** Thẻ đề xuất thao tác ERP kèm câu trả lời */
  actions?: ActionCard[] | null
}

interface ChatMemory {
  saved: { id: string; kind: string; content: string }[]
  forgotten: string[]
  used: {
    notes: string[]
    habits: string[]
    cases: number
    recent: number
    history: { session_id: string; title: string; date: string }[]
  }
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
  web_sources?: WebSource[]
  web_search_available?: boolean
  actions?: ActionCard[] | null
  /** Câu hỏi của người dùng: các file câu hỏi này dùng */
  files?: { id: string; name: string }[]
}

/** POST /ai/chat/{session_id}/messages/{message_id}/web-search: kết quả tìm thêm trên web cho một câu trả lời */
interface WebSearchResponse {
  message_id: string
  web_sources: WebSource[]
  /** Số hiệu văn bản kết quả web nhắc tới mà kho chưa có */
  missing_documents: string[]
}

interface ChatSessionDetail {
  session_id: string
  title: string | null
  status: string
  messages: ChatHistoryMessage[]
  /** File còn gắn với cuộc trò chuyện */
  files?: ChatFile[]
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
/** stage/step: tiến trình; delta: một đoạn chữ của câu xã giao AI đang viết (ghép lại là câu trả lời) */
type ChatProgressEvent =
  | { type: 'stage'; stage: ChatStage }
  | { type: 'step'; text: string }
  | { type: 'delta'; text: string }

export type ActionStatus =
  | 'proposed'
  | 'expired'
  | 'dismissed'
  | 'superseded'
  | 'claimed'
  | 'applied'
  | 'stale'
  | 'failed'
  | 'undo_claimed'
  | 'undone'

export interface ActionChange {
  field: string
  label: string
  before: string
  after: string
}

export interface ActionEvidence {
  label: string
  document_number?: string | null
  structure_path?: string | null
}

/** Thẻ đề xuất thao tác ERP (spec AI 2026-11-21-agent-confirmed-actions §3.3): chữ do code dựng. */
export interface ActionCard {
  id: string
  label: string
  kind: 'set_product_tax_category' | 'update_company_tax_profile'
  title: string
  changes: ActionChange[]
  evidence: ActionEvidence[]
  status: ActionStatus
  expires_at: string
  undo_until?: string | null
  result_detail?: string | null
  sync_pending?: boolean
}

export type {
  AiErrorBody,
  ChatStage,
  ChatProgressEvent,
  ChatCompanyContext,
  ChatMemory,
  CompanyProfile,
  MemoryAddress,
  MemoryItem,
  MemoryOverview,
  ChatRequest,
  ChatFile,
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
  ChatProductList,
  WebSource,
  WebSearchResponse
}
