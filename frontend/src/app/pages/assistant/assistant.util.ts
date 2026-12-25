import { formatDateText } from '@/shared/design-system'
import type {
  ChatHistoryMessage,
  ChatResponse,
  ChatSessionDetail,
  ChatProgressEvent,
  ChatStage,
  Citation
} from '@/shared/types/ai.type'
import type { ThinkingStep } from '@/shared/design-system'
import type { AssistantTurn, CitationGroup, ThinkingTrace, ThreadItem } from './assistant.type'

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
/**
 * Gộp citation cùng nhãn và đánh số 1, 2, 3… theo thứ tự câu trả lời nhắc tới (góp ý 16/11: số [C7], [C12]… là nhãn nội
 * bộ của ngữ cảnh, không theo thứ tự đọc); nguồn không được nhắc trong câu trả lời xếp sau, giữ thứ tự gốc.
 */
function groupCitations(citations: Citation[], answer = ''): CitationGroup[] {
  const groups = groupByLabel(citations)
  const order = [...answer.matchAll(/\[(C\d+)\]/g)].map((m) => m[1])
  const rank = (g: CitationGroup) => {
    const i = order.indexOf(g.label)
    return i === -1 ? order.length + groups.indexOf(g) : i
  }
  return [...groups].sort((a, b) => rank(a) - rank(b)).map((g, i) => (g.n === undefined ? g : { ...g, n: i + 1 }))
}

function groupByLabel(citations: Citation[]): CitationGroup[] {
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
      quotes: [c.quote],
      chunkId: c.chunk_id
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
  productResolution: res.product_resolution,
  memory: res.memory ?? null,
  webSources: res.web_sources ?? [],
  webSearchAvailable: Boolean(res.web_search_available),
  actions: res.actions ?? []
})

const historyToItem = (m: ChatHistoryMessage): ThreadItem => {
  if (m.role === 'user')
    return {
      kind: 'user',
      key: m.message_id,
      text: m.content,
      time: clock(m.created_at),
      ...(m.files?.length ? { files: m.files.map((f) => f.name) } : {})
    }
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
    productResolution: m.product_resolution ?? null,
    webSources: m.web_sources ?? [],
    webSearchAvailable: Boolean(m.web_search_available),
    actions: m.actions ?? []
  }
}

/**
 * Dòng xem trước trong lịch sử: câu trả lời lưu ở dạng markdown nên bỏ dấu **, nhãn [C12], dấu | và dòng kẻ của bảng,
 * gạch đầu dòng; gộp khoảng trắng.
 */
const plainExcerpt = (text: string | null | undefined): string =>
  (text ?? '')
    .replace(/\[C\d+\]/g, '')
    .replace(/\*\*/g, '')
    .replace(/^\s*\|?(\s*:?-{3,}:?\s*\|)+\s*$/gm, '')
    .replace(/\|/g, ' ')
    .replace(/^\s*(?:[-*•]|\d+[.)])\s+/gm, '')
    .replace(/\s+/g, ' ')
    .trim()

/**
 * Chữ cố định của trang theo cách xưng hô trợ lý đã nhớ cho tài khoản (research 2026-11-17 §4.2): "Anh/chị" thành
 * cách người dùng muốn được gọi. Không có bộ nhớ thì giữ nguyên.
 */
const addressText = (text: string, address?: { user: string } | null): string => {
  const user = address?.user
  if (!user || user === 'anh/chị') return text
  return text.replace(/([Aa])nh\/chị/g, (_, a: string) =>
    a === 'A' ? user.charAt(0).toUpperCase() + user.slice(1) : user
  )
}

const historyToThread = (detail: ChatSessionDetail): ThreadItem[] => detail.messages.map(historyToItem)

/** Chữ hiện trong bong bóng đang chờ theo giai đoạn AI báo về; chưa có giai đoạn thì dùng chữ mặc định */
const STAGE_LABELS: Record<ChatStage, string> = {
  understanding: 'Đang đọc câu hỏi…',
  searching: 'Đang tìm văn bản pháp luật liên quan…',
  drafting: 'Đang soạn câu trả lời…',
  checking: 'Đang kiểm tra lại căn cứ…',
  revising: 'Đang chỉnh lại câu trả lời…',
  replying: 'Đang trả lời…'
}

const stageLabel = (stage: ChatStage | null): string | undefined => (stage ? STAGE_LABELS[stage] : undefined)

/** Tên giai đoạn đã xong trong khối "Đã suy nghĩ" */
const STAGE_DONE_LABELS: Record<ChatStage, string> = {
  understanding: 'Đọc câu hỏi',
  searching: 'Tìm văn bản pháp luật',
  drafting: 'Soạn câu trả lời',
  checking: 'Kiểm tra căn cứ',
  revising: 'Chỉnh lại câu trả lời',
  replying: 'Trả lời'
}

/** Ghi một sự kiện tiến trình: giai đoạn mới đóng giai đoạn trước; dòng mô tả thuộc giai đoạn gần nhất */
const addProgress = (trace: ThinkingTrace, event: ChatProgressEvent, now: number): ThinkingTrace => {
  // Đoạn chữ của câu trả lời không phải một bước suy nghĩ
  if (event.type === 'delta') return trace
  const stages = trace.stages.slice()
  const last = stages[stages.length - 1]
  if (event.type === 'stage') {
    if (last?.stage === event.stage) return trace
    if (last) stages[stages.length - 1] = { ...last, endedAt: now }
    stages.push({ stage: event.stage, startedAt: now, steps: [] })
  } else if (last) {
    stages[stages.length - 1] = { ...last, steps: [...last.steps, event.text] }
  } else {
    stages.push({ stage: 'understanding', startedAt: trace.startedAt, steps: [event.text] })
  }
  return { ...trace, stages }
}

const finishTrace = (trace: ThinkingTrace, now: number): ThinkingTrace => ({
  ...trace,
  endedAt: now,
  stages: trace.stages.map((s) => (s.endedAt === undefined ? { ...s, endedAt: now } : s))
})

/** Có đáng hiện khối suy nghĩ không: câu xã giao (chỉ đọc câu hỏi rồi trả lời) thì không */
const worthShowing = (trace: ThinkingTrace | null | undefined): trace is ThinkingTrace =>
  Boolean(trace?.stages.some((s) => s.stage !== 'understanding' && s.stage !== 'replying'))

const thinkingSteps = (trace: ThinkingTrace): ThinkingStep[] =>
  trace.stages.map((s) => {
    const active = s.endedAt === undefined
    return {
      label: active ? STAGE_LABELS[s.stage] : STAGE_DONE_LABELS[s.stage],
      active,
      seconds: active ? undefined : Math.max(0, (s.endedAt! - s.startedAt) / 1000),
      details: s.steps
    }
  })

/**
 * Chèn thẻ đọc file (Đợt 5) vào luồng chat. Thẻ nhớ số câu hỏi đã có lúc đính kèm và đứng ngay trước câu hỏi kế tiếp
 * (thẻ chưa có câu hỏi sau thì ở cuối, theo thứ tự đính kèm), nên không chen giữa câu hỏi và câu trả lời, kể cả khi tải
 * lại lịch sử bỏ thông báo cục bộ.
 */
const interleave = <T, C extends { afterQuestions: number }>(
  items: T[],
  cards: C[],
  isQuestion: (item: T) => boolean
) => {
  const out: Array<{ item: T; index: number } | { card: C }> = []
  let asked = 0
  items.forEach((item, index) => {
    if (isQuestion(item)) {
      cards.filter((card) => card.afterQuestions === asked).forEach((card) => out.push({ card }))
      asked += 1
    }
    out.push({ item, index })
  })
  cards.filter((card) => card.afterQuestions >= asked).forEach((card) => out.push({ card }))
  return out
}

export {
  interleave,
  newSessionId,
  stageLabel,
  addProgress,
  finishTrace,
  worthShowing,
  thinkingSteps,
  plainExcerpt,
  addressText,
  nextLocalKey,
  clock,
  citationNumber,
  groupCitations,
  responseToTurn,
  historyToThread
}

/** Số sản phẩm tối đa gắn vào một câu hỏi (ô chọn sản phẩm và "Hỏi trợ lý về sản phẩm này") */
export const MAX_CONTEXT_PRODUCTS = 3
