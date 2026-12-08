import { groupCitations, interleave } from './assistant.util'

it('numbers citations in the order the answer cites them, uncited sources last (feedback 16/11)', () => {
  const cite = (label: string, doc: string) => ({
    chunk_id: label,
    document_number: doc,
    structure_path: 'Điều 1',
    quote: 'q ' + label,
    label
  })
  const groups = groupCitations([cite('C7', 'A'), cite('C12', 'B'), cite('C9', 'C')], 'x [C12] y [C7] z [C12]')
  expect(groups.map((g) => [g.label, g.n])).toEqual([
    ['C12', 1],
    ['C7', 2],
    ['C9', 3]
  ])
})

it('addressText puts the remembered address into fixed texts', async () => {
  const { addressText } = await import('./assistant.util')
  expect(addressText('Anh/chị trả lời; em ghi nhận cho anh/chị.', { user: 'bố' })).toBe(
    'Bố trả lời; em ghi nhận cho bố.'
  )
  expect(addressText('Anh/chị trả lời.', { user: 'anh/chị' })).toBe('Anh/chị trả lời.')
  expect(addressText('Anh/chị trả lời.', null)).toBe('Anh/chị trả lời.')
})

it('keeps the web sources of a reply and of a reopened conversation (spec 2026-11-20-web-search)', async () => {
  const { responseToTurn, historyToThread } = await import('./assistant.util')
  const web = [
    { label: 'W1', title: 'T', url: 'https://vbpl.vn/a', domain: 'vbpl.vn', kind: 'official' as const, documents: [] }
  ]
  const reply = {
    session_id: 's',
    message_id: 'm',
    answer: 'A',
    citations: [],
    confidence: 1,
    needs_expert: false,
    clarification: null,
    clarification_options: null,
    caveats: [],
    status: 'answered' as const,
    error_code: null,
    citation_check: null,
    intent: 'x',
    trace_id: 't',
    product_resolution: null
  }
  expect(responseToTurn({ ...reply, web_sources: web }).webSources).toEqual(web)
  expect(responseToTurn(reply).webSources).toEqual([])
  const message = {
    message_id: 'm',
    role: 'assistant' as const,
    content: 'A',
    intent: null,
    confidence: null,
    needs_expert: null,
    clarification: null,
    caveats: [],
    reviewed_by: null,
    reviewed_at: null,
    review_status: null,
    review_reason: null,
    reply_to_message_id: null,
    is_correct: null,
    feedback_note: null,
    citations: [],
    created_at: '2026-11-20T00:00:00Z',
    web_sources: web
  }
  const [item] = historyToThread({ session_id: 's', title: null, status: 'active', messages: [message] })
  expect(item.kind === 'assistant' && item.webSources).toEqual(web)

  // spec AI 2026-11-21-agent-confirmed-actions: thẻ đề xuất đi theo câu trả lời và lịch sử như nguồn web
  const card = {
    id: 'a1',
    label: 'A1',
    kind: 'set_product_tax_category' as const,
    title: 'Đổi loại thuế sản phẩm Trà xanh',
    changes: [{ field: 'tax_category', label: 'Loại thuế GTGT', before: 'GTGT 8%', after: 'GTGT 10%' }],
    evidence: [],
    status: 'applied' as const,
    expires_at: '2026-11-21T09:30:00Z'
  }
  expect(responseToTurn({ ...reply, actions: [card] }).actions).toEqual([card])
  expect(responseToTurn(reply).actions).toEqual([])
  const [withCard] = historyToThread({
    session_id: 's',
    title: null,
    status: 'active',
    messages: [{ ...message, actions: [card] }]
  })
  expect(withCard.kind === 'assistant' && withCard.actions).toEqual([card])
})

it('puts import cards before the next question, never between a question and its answer (Đợt 5)', () => {
  const isQuestion = (item: string) => item.startsWith('q')
  const ids = (placed: ReturnType<typeof interleave<string, { afterQuestions: number; id: string }>>) =>
    placed.map((p) => ('card' in p ? p.card.id : p.item))
  const cards = [
    { afterQuestions: 0, id: 'x' },
    { afterQuestions: 1, id: 'y' },
    { afterQuestions: 1, id: 'z' },
    { afterQuestions: 2, id: 'w' },
    { afterQuestions: 5, id: 'v' }
  ]
  const placed = interleave(['n', 'q1', 'a1', 'q2', 'a2'], cards, isQuestion)
  expect(ids(placed)).toEqual(['n', 'x', 'q1', 'a1', 'y', 'z', 'q2', 'a2', 'w', 'v'])
  expect(placed.filter((p) => 'item' in p).map((p) => ('item' in p ? p.index : -1))).toEqual([0, 1, 2, 3, 4])
  // đính kèm khi q1 đang chờ: thẻ ở cuối, câu trả lời về sau vẫn đứng trước thẻ
  const pending = [{ afterQuestions: 1, id: 'y' }]
  expect(ids(interleave(['q1'], pending, isQuestion))).toEqual(['q1', 'y'])
  expect(ids(interleave(['q1', 'a1'], pending, isQuestion))).toEqual(['q1', 'a1', 'y'])
  expect(ids(interleave([], [{ afterQuestions: 3, id: 'v' }], isQuestion))).toEqual(['v'])
})

it('tin người dùng trong lịch sử mang tên các file đã dùng (spec AI 2026-11-30-chat-file-attachments)', async () => {
  const { historyToThread } = await import('./assistant.util')
  const question = {
    message_id: 'u1',
    role: 'user' as const,
    content: 'Hóa đơn này ghi thuế 8% đúng chưa?',
    intent: null,
    confidence: null,
    needs_expert: null,
    clarification: null,
    caveats: [],
    reviewed_by: null,
    reviewed_at: null,
    review_status: null,
    review_reason: null,
    reply_to_message_id: null,
    is_correct: null,
    feedback_note: null,
    citations: [],
    created_at: '2026-11-30T00:00:00Z'
  }
  const [withFiles, plain] = historyToThread({
    session_id: 's',
    title: null,
    status: 'active',
    messages: [
      { ...question, files: [{ id: 'f1', name: 'hoa-don.pdf' }] },
      { ...question, message_id: 'u2' }
    ]
  })
  expect(withFiles).toMatchObject({ kind: 'user', files: ['hoa-don.pdf'] })
  expect(plain).not.toHaveProperty('files')
})
