import aiService, { CHAT_TIMEOUT_MS } from './ai.service'
import http from './http.service'
import type { ChatProduct, ChatRequest } from '@/shared/types/ai.type'

vi.mock('./http.service', () => ({ default: { get: vi.fn(), post: vi.fn() } }))

const get = vi.mocked(http.get)
const post = vi.mocked(http.post)

const body: ChatRequest = { session_id: 's-1', question: 'Thuế GTGT của sữa?', company_context: {}, product_ids: [] }

beforeEach(() => {
  vi.clearAllMocks()
})

it('sendChat posts to /ai/chat with the given Idempotency-Key and a 65 s timeout', async () => {
  post.mockResolvedValue({ data: { status: 'answered' } } as never)
  await aiService.sendChat(body, 'key-1')
  expect(CHAT_TIMEOUT_MS).toBe(65_000)
  expect(post).toHaveBeenCalledTimes(1)
  expect(post).toHaveBeenCalledWith('/ai/chat', body, {
    timeout: 65_000,
    headers: { 'Idempotency-Key': 'key-1' }
  })
})

const PROGRESS = (stage: string) => `event: progress\ndata: {"stage": "${stage}"}\n\n`
const RESULT = 'event: result\ndata: {"session_id": "s-1", "status": "answered", "answer": "A"}\n\n'

/** http.post giả cho /ai/chat/stream: gọi onDownloadProgress như XHR với phần đã nhận, rồi trả cả body */
const streamed = (...parts: string[]) =>
  post.mockImplementationOnce((async (
    _url: string,
    _body: unknown,
    config: { onDownloadProgress?: (e: unknown) => void }
  ) => {
    let text = ''
    for (const part of parts) {
      text += part
      config.onDownloadProgress?.({ event: { target: { responseText: text } } })
    }
    return { data: text, status: 200, config: {}, request: {} }
  }) as never)

const responseError = (status: number, data: unknown) =>
  Object.assign(new Error('Request failed'), { isAxiosError: true, response: { status, data } })

it('streamChat reports each stage once as it arrives and returns the /ai/chat body', async () => {
  // Đoạn đầu cắt giữa sự kiện: chỉ báo giai đoạn khi nhận đủ sự kiện
  const first = PROGRESS('understanding')
  streamed(first.slice(0, 10), first.slice(10) + ': ping\n\n', PROGRESS('searching'), RESULT)
  const stages: string[] = []
  const { data } = await aiService.streamChat(body, 'key-1', (e) => e.type === 'stage' && stages.push(e.stage))
  expect(stages).toEqual(['understanding', 'searching'])
  expect(data).toEqual({ session_id: 's-1', status: 'answered', answer: 'A' })
  expect(post).toHaveBeenCalledWith(
    '/ai/chat/stream',
    body,
    expect.objectContaining({
      timeout: 65_000,
      responseType: 'text',
      headers: { 'Idempotency-Key': 'key-1', Accept: 'text/event-stream' }
    })
  )
})

it('streamChat passes stages and step lines in the order they arrive', async () => {
  const STEP = (text: string) => `event: step
data: ${JSON.stringify({ text })}

`
  streamed(PROGRESS('searching'), STEP('Tìm được 12 đoạn văn bản liên quan'), STEP(''), PROGRESS('drafting'), RESULT)
  const seen: unknown[] = []
  await aiService.streamChat(body, 'key-1', (e) => seen.push(e))
  expect(seen).toEqual([
    { type: 'stage', stage: 'searching' },
    { type: 'step', text: 'Tìm được 12 đoạn văn bản liên quan' },
    { type: 'stage', stage: 'drafting' }
  ])
})

it('streamChat passes reply pieces (delta) in order and still returns the saved body', async () => {
  const DELTA = (text: string) => `event: delta
data: ${JSON.stringify({ text })}

`
  streamed(PROGRESS('replying'), DELTA('Chào '), DELTA(''), DELTA('anh!'), RESULT)
  const seen: unknown[] = []
  const { data } = await aiService.streamChat(body, 'key-1', (e) => seen.push(e))
  expect(seen).toEqual([
    { type: 'stage', stage: 'replying' },
    { type: 'delta', text: 'Chào ' },
    { type: 'delta', text: 'anh!' }
  ])
  expect(data.answer).toBe('A')
})

it('streamChat turns an error event into an axios error with the AI code', async () => {
  streamed(PROGRESS('understanding'), 'event: error\ndata: {"code": "erp_unavailable", "detail": "ERP"}\n\n')
  await expect(aiService.streamChat(body, 'key-1')).rejects.toMatchObject({
    isAxiosError: true,
    response: { data: { code: 'erp_unavailable', detail: 'ERP' } }
  })
})

it('streamChat treats a stream cut before the result like a timeout', async () => {
  streamed(PROGRESS('understanding'))
  await expect(aiService.streamChat(body, 'key-1')).rejects.toMatchObject({ isAxiosError: true, code: 'ECONNABORTED' })
})

it('streamChat parses an error body sent before the stream opened', async () => {
  post.mockRejectedValueOnce(responseError(409, '{"code": "session_busy", "detail": "busy"}'))
  await expect(aiService.streamChat(body, 'key-1')).rejects.toMatchObject({
    response: { status: 409, data: { code: 'session_busy', detail: 'busy' } }
  })
  expect(post).toHaveBeenCalledTimes(1)
})

it('streamChat falls back to POST /ai/chat with the same key when the server has no stream endpoint', async () => {
  post.mockRejectedValueOnce(responseError(404, '{"code": "not_found", "detail": "Not Found"}'))
  post.mockResolvedValueOnce({ data: { status: 'answered' } } as never)
  const { data } = await aiService.streamChat(body, 'key-9')
  expect(data).toEqual({ status: 'answered' })
  expect(post).toHaveBeenLastCalledWith('/ai/chat', body, { timeout: 65_000, headers: { 'Idempotency-Key': 'key-9' } })
})

it('streamChat still reads the answer when an old proxy hands the whole stream back at once', async () => {
  post.mockResolvedValueOnce({
    data: PROGRESS('understanding') + RESULT,
    status: 200,
    config: {},
    request: {}
  } as never)
  const stages: string[] = []
  const { data } = await aiService.streamChat(body, 'key-1', (e) => e.type === 'stage' && stages.push(e.stage))
  expect(stages).toEqual(['understanding'])
  expect(data.answer).toBe('A')
})

it('newIdempotencyKey gives a fresh UUID each call', () => {
  const a = aiService.newIdempotencyKey()
  const b = aiService.newIdempotencyKey()
  expect(a).toMatch(/^[0-9a-f-]{36}$/)
  expect(a).not.toBe(b)
})

it('sendChat never retries on its own: a timeout rejects once', async () => {
  const timeout = Object.assign(new Error('timeout of 65000ms exceeded'), { isAxiosError: true, code: 'ECONNABORTED' })
  post.mockRejectedValue(timeout)
  await expect(aiService.sendChat(body, 'key-2')).rejects.toBe(timeout)
  expect(post).toHaveBeenCalledTimes(1)
})

it('listSessions uses page and size (default 20)', async () => {
  get.mockResolvedValue({ data: { items: [], page: 2, size: 20 } } as never)
  await aiService.listSessions(2)
  expect(get).toHaveBeenCalledWith('/ai/chat/sessions', { params: { page: 2, size: 20 } })
})

it('getSession encodes the session id in the path', async () => {
  get.mockResolvedValue({ data: { session_id: 'a b', messages: [] } } as never)
  await aiService.getSession('a b')
  expect(get).toHaveBeenCalledWith('/ai/chat/a%20b')
})

it('sendFeedback posts is_correct to the message feedback path', async () => {
  post.mockResolvedValue({ data: { message_id: 'm-1', is_correct: false, status: 'pending_expert' } } as never)
  await aiService.sendFeedback('s-1', 'm-1', { is_correct: false })
  expect(post).toHaveBeenCalledWith('/ai/chat/s-1/messages/m-1/feedback', { is_correct: false })
})

it('searchWeb posts to the answer web-search path without a body', async () => {
  post.mockResolvedValue({ data: { message_id: 'm 1', web_sources: [], missing_documents: [] } } as never)
  await aiService.searchWeb('s-1', 'm 1')
  expect(post).toHaveBeenCalledWith('/ai/chat/s-1/messages/m%201/web-search')
})

const product = (id: number, name: string, sku: string): ChatProduct => ({
  id,
  name,
  description: null,
  category_id: null,
  category: null,
  tax_category_id: 1,
  tax_code: 'VAT8',
  rate: '8.00',
  tax_type: 'VAT',
  treatment: 'TAXABLE',
  effective_from: '2025-07-01',
  effective_to: null,
  updated_at: '2026-10-20 08:00:00.123456',
  variants: [{ id: id * 10, sku, variant_name: 'Mặc định' }]
})

it('listProducts calls GET /ai/chat/products and filters by name or SKU without accents', async () => {
  get.mockResolvedValue({
    data: { items: [product(1, 'Sữa tươi tiệt trùng 1L', 'SUA-1L'), product(2, 'Nước mắm Nam Ngư', 'NM-500')] }
  } as never)
  expect((await aiService.listProducts('sua tuoi')).map((p) => p.id)).toEqual([1])
  expect((await aiService.listProducts('nm-500')).map((p) => p.id)).toEqual([2])
  expect((await aiService.listProducts('')).map((p) => p.id)).toEqual([1, 2])
  expect(get).toHaveBeenCalledWith('/ai/chat/products')
})
