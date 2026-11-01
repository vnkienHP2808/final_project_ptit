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
