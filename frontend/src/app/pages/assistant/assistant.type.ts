import type {
  ActionCard,
  ChatMemory,
  ChatStage,
  ChatStatus,
  Citation,
  ClarificationOption,
  ProductResolution,
  WebSource
} from '@/shared/types/ai.type'

interface UserTurn {
  kind: 'user'
  key: string
  text: string
  /** HH:mm */
  time: string
  /** Tên các file đính kèm câu hỏi này dùng */
  files?: string[]
}

interface AssistantTurn {
  kind: 'assistant'
  key: string
  /** message_id của AI, dùng cho feedback */
  messageId: string
  author: 'assistant' | 'expert'
  answer: string
  citations: Citation[]
  caveats: string[]
  /** Lịch sử phiên không trả status: chỉ suy ra được needs_clarification */
  status?: ChatStatus
  clarification: string | null
  options: ClarificationOption[]
  needsExpert: boolean
  isCorrect: boolean | null
  time: string
  productResolution: ProductResolution | null
  /** Bộ nhớ của lượt này (chỉ có khi vừa hỏi; lịch sử phiên không lưu) */
  memory?: ChatMemory | null
  /** Nguồn web tham khảo (chưa đối chiếu) khi kho thiếu văn bản */
  webSources?: WebSource[]
  /** Hiện nút "Tìm thêm trên web": câu trả lời có phần kho chưa có và chưa tìm web */
  webSearchAvailable?: boolean
  /** Thẻ đề xuất thao tác ERP (chỉ chạy khi người dùng xác nhận) */
  actions?: ActionCard[]
  /** Các bước AI đã làm cho câu này (chỉ có khi vừa hỏi qua stream; lịch sử phiên không lưu) */
  thinking?: ThinkingTrace
  /** Câu trả lời vừa tới: hiện dần từng chữ một lần */
  reveal?: boolean
}

/** Một giai đoạn trong khối "Đang suy nghĩ…": thời điểm (Date.now()) bắt đầu, kết thúc và các dòng mô tả */
interface ThinkingStage {
  stage: ChatStage
  startedAt: number
  endedAt?: number
  steps: string[]
}

interface ThinkingTrace {
  startedAt: number
  endedAt?: number
  stages: ThinkingStage[]
}

/** Thông báo trong luồng: slow = hết giờ chờ, info = 409, error = lỗi khác */
interface NoticeTurn {
  kind: 'notice'
  key: string
  tone: 'slow' | 'info' | 'error'
  text: string
}

type ThreadItem = UserTurn | AssistantTurn | NoticeTurn

/** Sản phẩm đang gắn làm ngữ cảnh (chip): từ ô chọn sản phẩm hoặc từ candidates của product_resolution */
interface ContextProduct {
  id: number
  name: string
}

/** Một nguồn hiển thị: các citation cùng nhãn (cùng chunk) gộp lại, mỗi citation góp một đoạn trích */
interface CitationGroup {
  key: string
  label: string
  n?: number
  documentNumber: string | null
  structurePath: string | null
  quotes: string[]
  /** Đoạn đầu tiên của nhóm, để mở đúng chỗ trong Kho luật */
  chunkId?: string
}

export type {
  UserTurn,
  AssistantTurn,
  NoticeTurn,
  ThreadItem,
  CitationGroup,
  ContextProduct,
  ThinkingStage,
  ThinkingTrace
}
