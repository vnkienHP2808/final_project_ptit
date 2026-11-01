import type { ChatStatus, Citation, ClarificationOption, ProductResolution } from '@/shared/types/ai.type'

interface UserTurn {
  kind: 'user'
  key: string
  text: string
  /** HH:mm */
  time: string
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
}

export type { UserTurn, AssistantTurn, NoticeTurn, ThreadItem, CitationGroup, ContextProduct }
