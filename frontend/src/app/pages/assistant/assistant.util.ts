import { formatDateText } from '@/shared/design-system'
import type {
  ChatCompanyContext,
  ChatHistoryMessage,
  ChatResponse,
  ChatSessionDetail,
  Citation
} from '@/shared/types/ai.type'
import type { AssistantTurn, CitationGroup, ThreadItem } from './assistant.type'

/** session_id do FE tạo (hợp đồng P1: khuyến nghị UUID) */
const newSessionId = () => crypto.randomUUID()

let localKey = 0
/** Khóa React cho tin nhắn chưa có id từ server */
const nextLocalKey = (prefix: string) => `${prefix}-${++localKey}`

const clock = (value: Date | string) => formatDateText(value, 'time')

/** "C12" → 12; nhãn lạ hoặc null → undefined */
const citationNumber = (label: string | null) => {
  const m = label ? /^C(\d+)$/.exec(label) : null
  return m ? Number(m[1]) : undefined
}

/** Gộp citation cùng nhãn (hợp đồng: nhiều phần tử có thể cùng label/chunk_id với quote khác nhau) */
function groupCitations(citations: Citation[]): CitationGroup[] {
  const groups = new Map<string, CitationGroup>()
  citations.forEach((c, i) => {
    const key = c.label ?? `#${i}`
    const found = groups.get(key)
    if (found) {
      if (!found.quotes.includes(c.quote)) found.quotes.push(c.quote)
      return
    }
    groups.set(key, {
      key,
      label: c.label ?? `Nguồn ${i + 1}`,
      n: citationNumber(c.label),
      documentNumber: c.document_number,
      structurePath: c.structure_path,
      quotes: [c.quote]
    })
  })
  return [...groups.values()]
}

const responseToTurn = (res: ChatResponse): AssistantTurn => ({
  kind: 'assistant',
  key: res.message_id,
  messageId: res.message_id,
  author: 'assistant',
  answer: res.answer,
  citations: res.citations,
  caveats: res.caveats,
  status: res.status,
  clarification: res.clarification,
  options: res.clarification_options ?? [],
  needsExpert: res.needs_expert,
  isCorrect: null,
  time: clock(new Date()),
  productResolution: res.product_resolution
})

const historyToItem = (m: ChatHistoryMessage): ThreadItem => {
  if (m.role === 'user') return { kind: 'user', key: m.message_id, text: m.content, time: clock(m.created_at) }
  return {
    kind: 'assistant',
    key: m.message_id,
    messageId: m.message_id,
    author: m.role,
    answer: m.content,
    citations: m.citations,
    caveats: m.caveats,
    // Lịch sử không có status/clarification_options: chỉ biết chắc là đang hỏi lại khi có clarification
    status: m.clarification ? 'needs_clarification' : undefined,
    clarification: m.clarification,
    options: [],
    needsExpert: Boolean(m.needs_expert),
    isCorrect: m.is_correct,
    time: clock(m.created_at),
    productResolution: m.product_resolution ?? null
  }
}

const historyToThread = (detail: ChatSessionDetail): ThreadItem[] => detail.messages.map(historyToItem)

/** Ngữ cảnh doanh nghiệp: có ít nhất một trường thì gửi (thay ngữ cảnh đã lưu của phiên), không thì gửi {} */
const toCompanyContext = (ctx: ChatCompanyContext): ChatCompanyContext => {
  const out: ChatCompanyContext = {}
  if (ctx.business_type?.trim()) out.business_type = ctx.business_type.trim()
  if (ctx.tax_method?.trim()) out.tax_method = ctx.tax_method.trim()
  if (ctx.industry?.trim()) out.industry = ctx.industry.trim()
  return out
}

export {
  newSessionId,
  nextLocalKey,
  clock,
  citationNumber,
  groupCitations,
  responseToTurn,
  historyToThread,
  toCompanyContext
}

/** Số sản phẩm tối đa gắn vào một câu hỏi (ô chọn sản phẩm và "Hỏi trợ lý về sản phẩm này") */
export const MAX_CONTEXT_PRODUCTS = 3
