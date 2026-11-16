import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders, type AxiosResponse } from 'axios'
import { MemoryRouter, useLocation, useNavigate } from 'react-router-dom'
import { ToastProvider } from '@/shared/design-system'
import aiService from '@/shared/services/ai.service'
import { AI_ERROR_MESSAGES, AI_GENERIC_ERROR, AI_PROXY_MISSING_MESSAGE } from '@/shared/services/ai-errors'
import type { ChatProduct, ChatResponse, ChatSessionDetail, ChatProgressEvent } from '@/shared/types/ai.type'
import AssistantPage from './index'
import AssistantConversation from './components/conversation'
import { STILL_WAITING_TEXT, TIMEOUT_RELOAD_DELAY_MS } from './hooks/use-assistant-chat'

vi.mock('@/shared/services/ai.service', () => {
  const sendChat = vi.fn()
  return {
    default: {
      newIdempotencyKey: vi.fn(),
      sendChat,
      // Trang gửi qua streamChat; các test dưới mô tả câu trả lời bằng sendChat như khi chưa có giai đoạn nào
      streamChat: vi.fn((body: unknown, key: string) => sendChat(body, key)),
      listSessions: vi.fn(),
      getSession: vi.fn(),
      sendFeedback: vi.fn(),
      listProducts: vi.fn()
    },
    CHAT_TIMEOUT_MS: 65_000
  }
})

const ai = vi.mocked(aiService)

const ok = <T,>(data: T) => ({ data }) as AxiosResponse<T>
const httpError = (status: number, data: unknown) => {
  const config = { headers: new AxiosHeaders(), url: '/ai/chat' }
  return new AxiosError('Request failed', 'ERR_BAD_RESPONSE', config, null, {
    status,
    data,
    headers: {},
    config,
    statusText: ''
  } as AxiosResponse)
}

// Câu trả lời mẫu thật trong hợp đồng (retail_003, rút gọn)
const answered = (sessionId: string): ChatResponse => ({
  session_id: sessionId,
  message_id: 'e1c0b9ca-b083-4016-94f0-0238ef7fe73d',
  answer:
    'Thuế GTGT đầu vào dùng đồng thời cho hoạt động chịu thuế và không chịu thuế chỉ được khấu trừ phần dùng cho hoạt động chịu thuế; [C2]\n\n- Phải **hạch toán riêng** thuế đầu vào [C2]',
  citations: [
    {
      chunk_id: '9aa20520-4568-49e7-9115-03eb5ace575b',
      document_number: '18/VBHN-BTC',
      structure_path: 'Điều 23',
      quote: '2. Thuế giá trị gia tăng đầu vào của hàng hóa … thì chỉ được khấu trừ …',
      label: 'C2'
    },
    {
      chunk_id: '9aa20520-4568-49e7-9115-03eb5ace575b',
      document_number: '18/VBHN-BTC',
      structure_path: 'Điều 23',
      quote:
        'Cơ sở kinh doanh phải hạch toán riêng thuế giá trị gia tăng đầu vào được khấu trừ và không được khấu trừ;',
      label: 'C2'
    }
  ],
  confidence: 0.97,
  needs_expert: false,
  clarification: null,
  clarification_options: null,
  caveats: ['Chưa xét trường hợp tài sản cố định dùng chung.'],
  status: 'answered',
  error_code: null,
  citation_check: null,
  intent: 'tax_question',
  trace_id: 'aaf11741-c38e-4d58-a2b0-700b00413d6b',
  product_resolution: null
})

// retail_019: needs_clarification có clarification_options
const clarify = (sessionId: string): ChatResponse => ({
  ...answered(sessionId),
  message_id: 'f895635a-4a5a-444e-9d5c-0d695091810a',
  answer: 'Vì quy định khác nhau theo loại hóa đơn bên bán cung cấp. [C1]',
  citations: [
    {
      chunk_id: '787e4b23-b4b4-4f62-8dd9-6e56d598b038',
      document_number: '254/2026/NĐ-CP',
      structure_path: 'Điều 14',
      quote: 'Trường hợp người bán hàng hóa …',
      label: 'C1'
    }
  ],
  caveats: [],
  clarification: 'Anh/chị cho biết siêu thị đang sử dụng hóa đơn điện tử có mã hay không có mã của cơ quan thuế?',
  clarification_options: [
    { choice: 'Hóa đơn có mã', rate: null, label: 'C1' },
    { choice: 'Hóa đơn không có mã', rate: null, label: 'C1' }
  ],
  status: 'needs_clarification'
})

const history = (sessionId: string): ChatSessionDetail => ({
  session_id: sessionId,
  title: 'Hệ thống POS mất kết nối',
  status: 'active',
  messages: [
    {
      message_id: 'u-1',
      role: 'user',
      content: 'Hệ thống POS mất kết nối internet trong vài giờ.',
      intent: null,
      confidence: null,
      needs_expert: false,
      clarification: null,
      caveats: [],
      reviewed_by: null,
      reviewed_at: null,
      review_status: 'unreviewed',
      review_reason: null,
      reply_to_message_id: null,
      is_correct: null,
      feedback_note: null,
      citations: [],
      created_at: '2026-10-30T03:12:32.004812+00:00'
    },
    {
      message_id: 'a-1',
      role: 'assistant',
      content: 'Câu trả lời đã lưu trong lịch sử.',
      intent: 'tax_question',
      confidence: 0.9,
      needs_expert: false,
      clarification: null,
      caveats: [],
      reviewed_by: null,
      reviewed_at: null,
      review_status: 'unreviewed',
      review_reason: null,
      reply_to_message_id: null,
      is_correct: null,
      feedback_note: null,
      citations: [],
      created_at: '2026-10-30T03:12:45.098211+00:00'
    }
  ]
})

/** Phiên với các tin [role, content] theo thứ tự */
const sessionWith = (sessionId: string, turns: ['user' | 'assistant', string][]): ChatSessionDetail => {
  const base = history(sessionId).messages
  return {
    ...history(sessionId),
    messages: turns.map(([role, content], i) => ({
      ...base[role === 'user' ? 0 : 1],
      message_id: `${sessionId}-${i}`,
      content
    }))
  }
}

const product = (id: number, name: string): ChatProduct => ({
  id,
  name,
  description: null,
  category_id: null,
  category: 'Sữa',
  tax_category_id: 1,
  tax_code: 'VAT5',
  rate: '5.00',
  tax_type: 'VAT',
  treatment: 'TAXABLE',
  effective_from: '2025-07-01',
  effective_to: null,
  updated_at: '2026-10-20 08:00:00.5',
  variants: [{ id: id * 10, sku: 'SKU-' + id, variant_name: 'Mặc định' }]
})

const LocationProbe = () => <span data-testid='search'>{useLocation().search}</span>

const renderPage = (entry = '/assistant') =>
  render(
    <MemoryRouter initialEntries={[entry]}>
      <ToastProvider>
        <AssistantPage />
        <LocationProbe />
      </ToastProvider>
    </MemoryRouter>
  )

const sessionInUrl = () => new URLSearchParams(screen.getByTestId('search').textContent ?? '').get('session')

const ask = async (text: string) => {
  const box = screen.getByRole('textbox', { name: 'Câu hỏi' })
  await userEvent.type(box, text)
  await userEvent.keyboard('{Enter}')
}

let keyCounter = 0
beforeEach(() => {
  vi.clearAllMocks()
  window.localStorage.clear()
  keyCounter = 0
  ai.newIdempotencyKey.mockImplementation(() => `key-${++keyCounter}`)
  ai.listSessions.mockResolvedValue(ok({ items: [], page: 1, size: 20 }))
  ai.getSession.mockRejectedValue(httpError(404, { code: 'not_found', detail: 'Session not found' }))
  ai.listProducts.mockResolvedValue([])
})

afterEach(() => {
  vi.useRealTimers()
})

it('creates a new session id in the URL and shows the empty state', async () => {
  renderPage()
  await waitFor(() => expect(sessionInUrl()).toMatch(/^[0-9a-f-]{36}$/))
  expect(screen.getByText('Hỏi rõ vấn đề. Hiểu rõ căn cứ.')).toBeInTheDocument()
  // Phiên mới do FE tạo thì không cần tải lịch sử
  expect(ai.getSession).not.toHaveBeenCalled()
})

it.each([
  ['HTML from the frontend fallback', '<!doctype html><html><body>SPA</body></html>'],
  ['an object without items', {}],
  ['a null body', null]
])('keeps the chatbot usable when the session API returns %s with HTTP 200', async (_, body) => {
  ai.listSessions.mockResolvedValue(ok(body) as never)
  renderPage()
  expect(await screen.findByText(AI_GENERIC_ERROR)).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Cuộc trò chuyện mới' })).toBeEnabled()
  expect(screen.getByText('Hỏi rõ vấn đề. Hiểu rõ căn cứ.')).toBeInTheDocument()
})

it('the waiting bubble follows the stage the AI reports, then gives way to the answer', async () => {
  let resolve!: (v: AxiosResponse<ChatResponse>) => void
  let report!: (event: ChatProgressEvent) => void
  ai.streamChat.mockImplementationOnce((_body, _key, onProgress) => {
    report = onProgress!
    return new Promise((r) => (resolve = r))
  })
  renderPage()
  await waitFor(() => expect(sessionInUrl()).not.toBeNull())
  const sid = sessionInUrl()!

  await ask('Nước khoáng chịu thuế GTGT bao nhiêu?')
  expect(screen.getByText('Đang tra cứu văn bản…')).toBeInTheDocument()
  // Chỉ mới đọc câu hỏi: vẫn là bong bóng chờ một dòng (câu xã giao dừng ở đây)
  act(() => report({ type: 'stage', stage: 'understanding' }))
  expect(screen.getByText('Đang đọc câu hỏi…')).toBeInTheDocument()

  // Tìm văn bản: thành khối "Đang suy nghĩ…" liệt kê giai đoạn và các dòng mô tả
  act(() => report({ type: 'step', text: 'Câu hỏi về thuế giá trị gia tăng' }))
  act(() => report({ type: 'stage', stage: 'searching' }))
  act(() => report({ type: 'step', text: 'Đọc 4 đoạn từ 69/2025/TT-BTC' }))
  expect(screen.getByRole('button', { name: /Đang suy nghĩ…/ })).toHaveAttribute('aria-expanded', 'true')
  expect(screen.getByText('Đọc câu hỏi')).toBeInTheDocument()
  expect(screen.getByText('Câu hỏi về thuế giá trị gia tăng')).toBeInTheDocument()
  expect(screen.getByText('Đang tìm văn bản pháp luật liên quan…')).toBeInTheDocument()
  expect(screen.getByText('Đọc 4 đoạn từ 69/2025/TT-BTC')).toBeInTheDocument()
  act(() => report({ type: 'stage', stage: 'checking' }))
  expect(screen.getByText('Tìm văn bản pháp luật')).toBeInTheDocument()
  expect(screen.getByText('Đang kiểm tra lại căn cứ…')).toBeInTheDocument()

  await act(async () => resolve(ok(answered(sid))))
  // Xong: khối thu gọn thành "Đã suy nghĩ N giây", bấm để mở lại các bước
  const head = screen.getByRole('button', { name: /Đã suy nghĩ \d+ giây/ })
  expect(head).toHaveAttribute('aria-expanded', 'false')
  expect(screen.queryByText('Đọc 4 đoạn từ 69/2025/TT-BTC')).toBeNull()
  // Câu trả lời hiện dần rồi đủ, kèm nguồn
  expect(
    await screen.findByText(/chỉ được khấu trừ phần dùng cho hoạt động chịu thuế/, {}, { timeout: 4000 })
  ).toBeInTheDocument()
  await userEvent.click(head)
  expect(screen.getByText('Đọc 4 đoạn từ 69/2025/TT-BTC')).toBeInTheDocument()
  expect(screen.getByText('Kiểm tra căn cứ')).toBeInTheDocument()
})

it('a reply that only read the question shows no thinking panel and appears at once', async () => {
  ai.streamChat.mockImplementationOnce(async (_body, _key, onProgress) => {
    onProgress!({ type: 'stage', stage: 'understanding' })
    onProgress!({ type: 'stage', stage: 'replying' })
    return ok({ ...answered(sessionInUrl()!), answer: 'Chào anh/chị, tôi có thể giúp gì?' })
  })
  renderPage()
  await waitFor(() => expect(sessionInUrl()).not.toBeNull())
  await ask('chào bạn')
  expect(await screen.findByText('Chào anh/chị, tôi có thể giúp gì?')).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: /suy nghĩ/ })).toBeNull()
})

it('sending shows the question and a waiting bubble, then the answer with citations and caveats', async () => {
  let resolve!: (v: AxiosResponse<ChatResponse>) => void
  ai.sendChat.mockImplementation(() => new Promise((r) => (resolve = r)))
  renderPage()
  await waitFor(() => expect(sessionInUrl()).not.toBeNull())
  const sid = sessionInUrl()!

  await ask('Thuế GTGT đầu vào dùng chung được khấu trừ thế nào?')
  expect(screen.getByText('Thuế GTGT đầu vào dùng chung được khấu trừ thế nào?')).toBeInTheDocument()
  expect(screen.getByText('Đang tra cứu văn bản…')).toBeInTheDocument()
  expect(ai.sendChat).toHaveBeenCalledWith(
    {
      session_id: sid,
      question: 'Thuế GTGT đầu vào dùng chung được khấu trừ thế nào?',
      company_context: {},
      product_ids: []
    },
    'key-1'
  )

  await act(async () => resolve(ok(answered(sid))))
  expect(screen.queryByText('Đang tra cứu văn bản…')).toBeNull()
  expect(screen.getByText(/chỉ được khấu trừ phần dùng cho hoạt động chịu thuế/)).toBeInTheDocument()
  expect(screen.getByText('hạch toán riêng').tagName).toBe('STRONG')
  expect(screen.getByText('Đã trả lời')).toBeInTheDocument()
  // Lưu ý và căn cứ thu vào một hàng (spec 2026-11-16-ai-answer-compact); hai trích dẫn cùng nhãn C2 là một nguồn
  expect(screen.queryByText('Chưa xét trường hợp tài sản cố định dùng chung.')).toBeNull()
  await userEvent.click(screen.getByRole('button', { name: /1 lưu ý/ }))
  expect(screen.getByText('Chưa xét trường hợp tài sản cố định dùng chung.')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: /Căn cứ: 1 văn bản/ }))
  expect(screen.getByRole('button', { name: /^1\s*Điều 23$/ })).toBeInTheDocument()

  // Bấm nhãn [C2] trong câu trả lời mở nguồn trong SidePanel; số hiển thị theo thứ tự trích dẫn nên C2 là nguồn 1
  await userEvent.click(screen.getAllByRole('button', { name: 'Nguồn 1' })[0])
  const panel = await screen.findByRole('dialog', { name: '18/VBHN-BTC' })
  expect(within(panel).getByText('Nguồn trích dẫn C2')).toBeInTheDocument()
  expect(within(panel).getByText(/Cơ sở kinh doanh phải hạch toán riêng/)).toBeInTheDocument()
  expect(within(panel).getByText(/chỉ được khấu trừ …/)).toBeInTheDocument()
})

it('needs_clarification shows the options; picking one sends the choice in the same session with a new key', async () => {
  ai.sendChat.mockImplementation((body) => Promise.resolve(ok(clarify(body.session_id))))
  renderPage()
  await waitFor(() => expect(sessionInUrl()).not.toBeNull())
  const sid = sessionInUrl()!
  await ask('POS mất kết nối thì hóa đơn xử lý sao?')

  expect(
    await screen.findByText(
      'Anh/chị cho biết siêu thị đang sử dụng hóa đơn điện tử có mã hay không có mã của cơ quan thuế?'
    )
  ).toBeInTheDocument()
  expect(screen.getByText('Cần bổ sung')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Hóa đơn không có mã' }))
  await waitFor(() => expect(ai.sendChat).toHaveBeenCalledTimes(2))
  expect(ai.sendChat.mock.calls[1]).toEqual([
    { session_id: sid, question: 'Hóa đơn không có mã', company_context: {}, product_ids: [] },
    'key-2'
  ])
})

it('409 request_in_progress shows the info message and does not resend', async () => {
  ai.sendChat.mockRejectedValue(httpError(409, { code: 'request_in_progress', detail: 'in progress' }))
  renderPage()
  await waitFor(() => expect(sessionInUrl()).not.toBeNull())
  await ask('Câu hỏi')
  expect(await screen.findByText(AI_ERROR_MESSAGES.request_in_progress)).toBeInTheDocument()
  expect(ai.sendChat).toHaveBeenCalledTimes(1)
})

it('409 session_busy shows its message and does not resend', async () => {
  ai.sendChat.mockRejectedValue(httpError(409, { code: 'session_busy', detail: 'busy' }))
  renderPage()
  await waitFor(() => expect(sessionInUrl()).not.toBeNull())
  await ask('Câu hỏi')
  expect(await screen.findByText(AI_ERROR_MESSAGES.session_busy)).toBeInTheDocument()
  expect(ai.sendChat).toHaveBeenCalledTimes(1)
})

it('an unknown error code shows the server detail', async () => {
  ai.sendChat.mockRejectedValue(httpError(422, { code: 'brand_new', detail: 'Sản phẩm đã chọn không còn kinh doanh' }))
  renderPage()
  await waitFor(() => expect(sessionInUrl()).not.toBeNull())
  await ask('Câu hỏi')
  expect(await screen.findByText('Sản phẩm đã chọn không còn kinh doanh')).toBeInTheDocument()
})

it('504 shows the slow note, keeps the composer locked, and reloads the session after 5 s without resending', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
  ai.sendChat.mockRejectedValue(httpError(504, { code: 'ai_timeout', detail: 'AI service xử lý quá lâu' }))
  renderPage()
  await waitFor(() => expect(sessionInUrl()).not.toBeNull())
  const sid = sessionInUrl()!
  // Lịch sử đã lưu đúng câu vừa gửi kèm câu trả lời
  ai.getSession.mockResolvedValue(
    ok(
      sessionWith(sid, [
        ['user', 'Câu hỏi dài'],
        ['assistant', 'Câu trả lời đã lưu trong lịch sử.']
      ])
    )
  )

  await user.type(screen.getByRole('textbox', { name: 'Câu hỏi' }), 'Câu hỏi dài{Enter}')
  expect(await screen.findByText('Câu hỏi đang được xử lý lâu hơn bình thường')).toBeInTheDocument()
  // Có chữ trong ô mà nút gửi vẫn khóa: chờ tải lại xong mới hỏi tiếp được
  await user.type(screen.getByRole('textbox', { name: 'Câu hỏi' }), 'Câu tiếp')
  expect(screen.getByRole('button', { name: 'Gửi câu hỏi' })).toBeDisabled()
  expect(ai.getSession).not.toHaveBeenCalled()

  await act(async () => {
    vi.advanceTimersByTime(TIMEOUT_RELOAD_DELAY_MS)
  })
  await waitFor(() => expect(ai.getSession).toHaveBeenCalledWith(sid))
  expect(await screen.findByText('Câu trả lời đã lưu trong lịch sử.')).toBeInTheDocument()
  expect(ai.sendChat).toHaveBeenCalledTimes(1)
})

it('an axios timeout behaves like 504', async () => {
  ai.sendChat.mockRejectedValue(
    new AxiosError('timeout of 65000ms exceeded', 'ECONNABORTED', { headers: new AxiosHeaders() })
  )
  renderPage()
  await waitFor(() => expect(sessionInUrl()).not.toBeNull())
  await ask('Câu hỏi')
  expect(await screen.findByText('Câu hỏi đang được xử lý lâu hơn bình thường')).toBeInTheDocument()
  expect(ai.sendChat).toHaveBeenCalledTimes(1)
})

it('404 without the AI body (proxy not deployed) shows the offline state instead of breaking', async () => {
  ai.listSessions.mockRejectedValue(
    httpError(404, { timestamp: 'x', status: 404, error: 'Not Found', path: '/api/ai' })
  )
  renderPage()
  expect(await screen.findByText('Trợ lý AI chưa sẵn sàng')).toBeInTheDocument()
  expect(screen.queryByRole('textbox', { name: 'Câu hỏi' })).toBeNull()
})

it('feedback sends is_correct for the right message_id and marks the choice', async () => {
  ai.sendChat.mockImplementation((body) => Promise.resolve(ok(answered(body.session_id))))
  ai.sendFeedback.mockResolvedValue(
    ok({ message_id: 'e1c0b9ca-b083-4016-94f0-0238ef7fe73d', is_correct: false, status: 'pending_expert' })
  )
  renderPage()
  await waitFor(() => expect(sessionInUrl()).not.toBeNull())
  const sid = sessionInUrl()!
  await ask('Câu hỏi')
  await screen.findByText('Đã trả lời')
  await userEvent.click(screen.getByRole('button', { name: 'Cần xem lại' }))
  expect(ai.sendFeedback).toHaveBeenCalledWith(sid, 'e1c0b9ca-b083-4016-94f0-0238ef7fe73d', { is_correct: false })
  await waitFor(() =>
    expect(screen.getByRole('button', { name: 'Cần xem lại' })).toHaveAttribute('aria-pressed', 'true')
  )
})

it('while waiting, a second question cannot be sent', async () => {
  ai.sendChat.mockImplementation(() => new Promise(() => {}))
  renderPage()
  await waitFor(() => expect(sessionInUrl()).not.toBeNull())
  await ask('Câu thứ nhất')
  await userEvent.type(screen.getByRole('textbox', { name: 'Câu hỏi' }), 'Câu thứ hai')
  expect(screen.getByRole('button', { name: 'Gửi câu hỏi' })).toBeDisabled()
  await userEvent.keyboard('{Enter}')
  expect(ai.sendChat).toHaveBeenCalledTimes(1)
})

it('opens a session from the URL and from the history list; loads more pages; starts a new conversation', async () => {
  const items = Array.from({ length: 20 }, (_, i) => ({
    id: 'sess-' + i,
    title: 'Phiên số ' + i,
    status: 'active',
    updated_at: '2026-10-30T03:12:45.120394Z',
    last_message_excerpt: 'Trích đoạn ' + i
  }))
  ai.listSessions.mockImplementation((page: number) =>
    Promise.resolve(
      ok(
        page === 1
          ? { items, page: 1, size: 20 }
          : { items: [{ ...items[0], id: 'sess-old', title: 'Phiên cũ nhất' }], page: 2, size: 20 }
      )
    )
  )
  ai.getSession.mockImplementation((id: string) => Promise.resolve(ok(history(id))))
  renderPage('/assistant?session=sess-3')

  expect(await screen.findByText('Câu trả lời đã lưu trong lịch sử.')).toBeInTheDocument()
  expect(ai.getSession).toHaveBeenCalledWith('sess-3')
  expect(await screen.findByText('Phiên số 0')).toBeInTheDocument()
  expect(screen.getByText('Trích đoạn 0')).toBeInTheDocument()

  await userEvent.click(screen.getByRole('button', { name: 'Tải thêm' }))
  expect(await screen.findByText('Phiên cũ nhất')).toBeInTheDocument()
  expect(ai.listSessions).toHaveBeenLastCalledWith(2, 20)
  expect(screen.queryByRole('button', { name: 'Tải thêm' })).toBeNull()

  await userEvent.click(screen.getByText('Phiên số 5'))
  await waitFor(() => expect(sessionInUrl()).toBe('sess-5'))
  await waitFor(() => expect(ai.getSession).toHaveBeenCalledWith('sess-5'))

  await userEvent.click(screen.getByRole('button', { name: 'Cuộc trò chuyện mới' }))
  await waitFor(() => expect(sessionInUrl()).toMatch(/^[0-9a-f-]{36}$/))
  expect(screen.getByText('Hỏi rõ vấn đề. Hiểu rõ căn cứ.')).toBeInTheDocument()
})

it('history shows feedback already given and the expert author', async () => {
  const h = history('sess-x')
  h.messages[1] = { ...h.messages[1], is_correct: true }
  h.messages.push({ ...h.messages[1], message_id: 'ex-1', role: 'expert', content: 'Bản sửa của chuyên gia.' })
  ai.getSession.mockResolvedValue(ok(h))
  renderPage('/assistant?session=sess-x')
  expect(await screen.findByText('Bản sửa của chuyên gia.')).toBeInTheDocument()
  expect(screen.getByText('Chuyên gia')).toBeInTheDocument()
  expect(screen.getAllByRole('button', { name: 'Đúng / Hữu ích' })[0]).toHaveAttribute('aria-pressed', 'true')
})

it('picks up to 3 products with the combobox and sends their ids', async () => {
  ai.listProducts.mockImplementation((q: string) =>
    Promise.resolve(
      [product(1, 'Sữa tươi 1L'), product(2, 'Sữa chua'), product(3, 'Sữa đặc'), product(4, 'Sữa bột')].filter((p) =>
        p.name.toLowerCase().includes(q.toLowerCase())
      )
    )
  )
  ai.sendChat.mockImplementation((body) => Promise.resolve(ok(answered(body.session_id))))
  renderPage()
  await waitFor(() => expect(sessionInUrl()).not.toBeNull())

  const picker = screen.getByRole('combobox', { name: 'Thêm sản phẩm' })
  for (const name of ['Sữa tươi 1L', 'Sữa chua', 'Sữa đặc']) {
    await userEvent.click(picker)
    await userEvent.type(picker, 'Sữa')
    await userEvent.click(await screen.findByRole('option', { name: new RegExp(name) }))
  }
  expect(ai.listProducts).toHaveBeenCalledWith('Sữa')
  expect(screen.getByText('Sữa tươi 1L')).toBeInTheDocument()
  expect(screen.getByRole('combobox', { name: 'Thêm sản phẩm' })).toBeDisabled()

  // Bỏ một sản phẩm
  await userEvent.click(screen.getAllByRole('button', { name: 'Bỏ ngữ cảnh' })[1])
  expect(screen.queryByText('Sữa chua')).toBeNull()

  await ask('Thuế suất các sản phẩm này?')
  expect(ai.sendChat.mock.calls[0][0].product_ids).toEqual([1, 3])
})

it('business context set in the dialog is sent as company_context', async () => {
  ai.sendChat.mockImplementation((body) => Promise.resolve(ok(answered(body.session_id))))
  renderPage()
  await waitFor(() => expect(sessionInUrl()).not.toBeNull())
  await userEvent.click(screen.getByRole('button', { name: 'Đổi' }))
  const dialog = await screen.findByRole('dialog', { name: 'Ngữ cảnh doanh nghiệp' })
  await userEvent.selectOptions(within(dialog).getByLabelText('Loại hình'), 'Hộ kinh doanh')
  await userEvent.type(within(dialog).getByLabelText('Ngành nghề'), 'Bán lẻ tạp hóa')
  await userEvent.click(within(dialog).getByRole('button', { name: 'Áp dụng' }))
  expect(screen.getByText('Hộ kinh doanh · Bán lẻ tạp hóa')).toBeInTheDocument()
  await ask('Kê khai thuế thế nào?')
  expect(ai.sendChat.mock.calls[0][0].company_context).toEqual({
    business_type: 'Hộ kinh doanh',
    industry: 'Bán lẻ tạp hóa'
  })
})

it('pipeline error (HTTP 200, status=error) shows the Vietnamese answer with the error badge', async () => {
  ai.sendChat.mockImplementation((body) =>
    Promise.resolve(
      ok({
        ...answered(body.session_id),
        answer: 'Hiện chưa thể xác định đầy đủ ngữ cảnh câu hỏi. Anh/chị vui lòng thử lại sau.',
        citations: [],
        caveats: [],
        status: 'error' as const,
        error_code: 'context_resolution_unavailable'
      })
    )
  )
  renderPage()
  await waitFor(() => expect(sessionInUrl()).not.toBeNull())
  await ask('Câu hỏi')
  expect(await screen.findByText(/Hiện chưa thể xác định đầy đủ ngữ cảnh/)).toBeInTheDocument()
  expect(screen.getByText('Có lỗi')).toBeInTheDocument()
})

// ---- Sửa sau review Đợt 6 ----

const proxyMissing = () => httpError(404, { timestamp: 'x', status: 404, error: 'Not Found', path: '/api/ai/chat' })

const renderConversation = (loadHistory = false) =>
  render(
    <MemoryRouter>
      <ToastProvider>
        <AssistantConversation variant='panel' sessionId='s-1' loadHistory={loadHistory} />
      </ToastProvider>
    </MemoryRouter>
  )

it('without onUnavailable, a missing proxy on send still tells the user the assistant is not ready (review 1)', async () => {
  ai.sendChat.mockRejectedValue(proxyMissing())
  renderConversation()
  await ask('Câu hỏi')
  expect(await screen.findByText(AI_PROXY_MISSING_MESSAGE)).toBeInTheDocument()
  await userEvent.type(screen.getByRole('textbox', { name: 'Câu hỏi' }), 'Câu khác')
  expect(screen.getByRole('button', { name: 'Gửi câu hỏi' })).toBeEnabled()
})

it('without onUnavailable, a missing proxy while loading the history shows the not-ready message (review 1)', async () => {
  ai.getSession.mockRejectedValue(proxyMissing())
  renderConversation(true)
  expect(await screen.findByText(AI_PROXY_MISSING_MESSAGE)).toBeInTheDocument()
})

const runTimeout = async (question: string) => {
  const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
  await user.type(screen.getByRole('textbox', { name: 'Câu hỏi' }), question + '{Enter}')
  expect(await screen.findByText('Câu hỏi đang được xử lý lâu hơn bình thường')).toBeInTheDocument()
  await act(async () => {
    vi.advanceTimersByTime(TIMEOUT_RELOAD_DELAY_MS)
  })
}

it('timeout in a multi-turn conversation: a reload without the new answer keeps the pending question (review 3)', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  ai.getSession.mockResolvedValue(ok(history('sess-m')))
  ai.sendChat.mockRejectedValue(httpError(504, { code: 'ai_timeout', detail: 'slow' }))
  renderPage('/assistant?session=sess-m')
  expect(await screen.findByText('Câu trả lời đã lưu trong lịch sử.')).toBeInTheDocument()

  // Lần tải lại vẫn chỉ có lượt cũ (câu hỏi mới chưa lưu): câu trả lời cũ không được coi là câu trả lời mới
  await runTimeout('Câu hỏi thứ hai')
  await waitFor(() => expect(ai.getSession).toHaveBeenCalledTimes(2))
  expect(await screen.findByText(STILL_WAITING_TEXT)).toBeInTheDocument()
  expect(screen.getByText('Câu hỏi thứ hai')).toBeInTheDocument()
  expect(screen.getByText('Câu hỏi đang được xử lý lâu hơn bình thường')).toBeInTheDocument()
  expect(screen.getByText('Câu trả lời đã lưu trong lịch sử.')).toBeInTheDocument()
  expect(ai.sendChat).toHaveBeenCalledTimes(1)
})

it('timeout: the question is saved but has no answer yet, so the thread is kept and the note is added (review 3)', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  ai.getSession.mockResolvedValue(ok(history('sess-m')))
  ai.sendChat.mockRejectedValue(httpError(504, { code: 'ai_timeout', detail: 'slow' }))
  renderPage('/assistant?session=sess-m')
  await screen.findByText('Câu trả lời đã lưu trong lịch sử.')
  const saved = history('sess-m')
  ai.getSession.mockResolvedValue(
    ok(
      sessionWith('sess-m', [
        ['user', saved.messages[0].content],
        ['assistant', saved.messages[1].content],
        ['user', 'Câu hỏi thứ hai']
      ])
    )
  )
  await runTimeout('Câu hỏi thứ hai')
  expect(await screen.findByText(STILL_WAITING_TEXT)).toBeInTheDocument()
  expect(screen.getByText('Câu hỏi thứ hai')).toBeInTheDocument()
  expect(screen.getByText('Câu hỏi đang được xử lý lâu hơn bình thường')).toBeInTheDocument()
})

it('timeout on the first question: 404 not_found on reload keeps the question and says it is still waiting (review 3)', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  ai.sendChat.mockRejectedValue(httpError(504, { code: 'ai_timeout', detail: 'slow' }))
  renderPage()
  await waitFor(() => expect(sessionInUrl()).not.toBeNull())
  // beforeEach: getSession trả 404 not_found (AI chưa lưu phiên)
  await runTimeout('Câu hỏi đầu tiên')
  await waitFor(() => expect(ai.getSession).toHaveBeenCalledTimes(1))
  expect(await screen.findByText(STILL_WAITING_TEXT)).toBeInTheDocument()
  expect(screen.getByText('Câu hỏi đầu tiên')).toBeInTheDocument()
  expect(screen.queryByText(AI_ERROR_MESSAGES.not_found)).toBeNull()
})

it('timeout: a repeated question only counts as answered when its own answer is saved (review 3)', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  const first = history('sess-m').messages[0].content
  ai.getSession.mockResolvedValue(ok(history('sess-m')))
  ai.sendChat.mockRejectedValue(httpError(504, { code: 'ai_timeout', detail: 'slow' }))
  renderPage('/assistant?session=sess-m')
  await screen.findByText('Câu trả lời đã lưu trong lịch sử.')
  // Hỏi lại đúng câu cũ: lịch sử chỉ có lượt cũ thì vẫn là đang chờ
  await runTimeout(first)
  expect(await screen.findByText(STILL_WAITING_TEXT)).toBeInTheDocument()
  expect(screen.getAllByText(first)).toHaveLength(2)
})

it('ambiguous product resolution shows the candidates; picking one sets it as context and resends the question (review 4)', async () => {
  ai.sendChat.mockImplementationOnce((body) =>
    Promise.resolve(
      ok({
        ...answered(body.session_id),
        message_id: 'amb-1',
        answer: 'Có nhiều sản phẩm khớp với "sữa tươi".',
        citations: [],
        caveats: [],
        status: 'needs_clarification' as const,
        clarification: 'Anh/chị đang hỏi về sản phẩm nào?',
        product_resolution: {
          status: 'ambiguous' as const,
          matched_by: 'partial' as const,
          products: [],
          candidates: [
            { id: 7, name: 'Sữa tươi Vinamilk 1L', skus: ['VNM-1L'] },
            { id: 8, name: 'Sữa tươi TH 1L', skus: ['TH-1L', 'TH-1L-B'] }
          ],
          more_candidates: true
        }
      })
    )
  )
  ai.sendChat.mockImplementation((body) => Promise.resolve(ok(answered(body.session_id))))
  renderPage()
  await waitFor(() => expect(sessionInUrl()).not.toBeNull())
  const sid = sessionInUrl()!
  await ask('Sữa tươi chịu thuế GTGT bao nhiêu?')

  expect(await screen.findByRole('button', { name: 'Sữa tươi Vinamilk 1L · VNM-1L' })).toBeInTheDocument()
  // Hộp chọn sản phẩm là khối riêng; câu hỏi bổ sung dữ kiện vẫn ở khối của nó
  expect(screen.getByRole('group', { name: 'Chọn sản phẩm' })).toBeInTheDocument()
  expect(screen.getByRole('group', { name: 'Trợ lý cần bổ sung thông tin' })).toHaveTextContent(
    'Anh/chị đang hỏi về sản phẩm nào?'
  )
  await userEvent.click(screen.getByRole('button', { name: 'Sữa tươi TH 1L · TH-1L' }))

  await waitFor(() => expect(ai.sendChat).toHaveBeenCalledTimes(2))
  expect(ai.sendChat.mock.calls[1]).toEqual([
    { session_id: sid, question: 'Sữa tươi chịu thuế GTGT bao nhiêu?', company_context: {}, product_ids: [8] },
    'key-2'
  ])
  // Sản phẩm vừa chọn thành chip ngữ cảnh
  expect(screen.getByText('Sữa tươi TH 1L')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Bỏ ngữ cảnh' })).toBeInTheDocument()
  // Câu hỏi được gửi lại hiện thành bong bóng mới
  await screen.findByText('Đã trả lời')
  expect(screen.getAllByText('Sữa tươi chịu thuế GTGT bao nhiêu?')).toHaveLength(2)
})

it('going Back to a conversation created in this tab reloads it instead of showing it empty (review 5)', async () => {
  const Back = () => {
    const navigate = useNavigate()
    return (
      <button type='button' onClick={() => navigate(-1)}>
        Quay lại
      </button>
    )
  }
  ai.listSessions.mockResolvedValue(
    ok({
      items: [
        {
          id: 'sess-b',
          title: 'Phiên B',
          status: 'active',
          updated_at: '2026-10-30T03:12:45.120394Z',
          last_message_excerpt: null
        }
      ],
      page: 1,
      size: 20
    })
  )
  ai.sendChat.mockImplementation((body) => Promise.resolve(ok(answered(body.session_id))))
  ai.getSession.mockImplementation((id: string) =>
    Promise.resolve(
      ok(
        id === 'sess-b'
          ? history(id)
          : sessionWith(id, [
              ['user', 'Câu hỏi phiên A'],
              ['assistant', 'Câu trả lời phiên A đã lưu.']
            ])
      )
    )
  )
  render(
    <MemoryRouter initialEntries={['/assistant']}>
      <ToastProvider>
        <AssistantPage />
        <LocationProbe />
        <Back />
      </ToastProvider>
    </MemoryRouter>
  )
  await waitFor(() => expect(sessionInUrl()).not.toBeNull())
  const sidA = sessionInUrl()!
  await ask('Câu hỏi phiên A')
  await screen.findByText('Đã trả lời')

  await userEvent.click(await screen.findByText('Phiên B'))
  await waitFor(() => expect(sessionInUrl()).toBe('sess-b'))
  expect(await screen.findByText('Câu trả lời đã lưu trong lịch sử.')).toBeInTheDocument()

  await userEvent.click(screen.getByRole('button', { name: 'Quay lại' }))
  await waitFor(() => expect(sessionInUrl()).toBe(sidA))
  await waitFor(() => expect(ai.getSession).toHaveBeenCalledWith(sidA))
  expect(await screen.findByText('Câu trả lời phiên A đã lưu.')).toBeInTheDocument()
  expect(screen.queryByText('Hỏi rõ vấn đề. Hiểu rõ căn cứ.')).toBeNull()
})

it('clicking the open conversation in the history list reloads it (review 5)', async () => {
  ai.listSessions.mockResolvedValue(
    ok({
      items: [
        {
          id: 'sess-3',
          title: 'Phiên số 3',
          status: 'active',
          updated_at: '2026-10-30T03:12:45.120394Z',
          last_message_excerpt: null
        }
      ],
      page: 1,
      size: 20
    })
  )
  ai.getSession.mockImplementation((id: string) => Promise.resolve(ok(history(id))))
  renderPage('/assistant?session=sess-3')
  expect(await screen.findByText('Câu trả lời đã lưu trong lịch sử.')).toBeInTheDocument()
  expect(ai.getSession).toHaveBeenCalledTimes(1)
  await userEvent.click(await screen.findByText('Phiên số 3'))
  await waitFor(() => expect(ai.getSession).toHaveBeenCalledTimes(2))
  expect(ai.getSession).toHaveBeenLastCalledWith('sess-3')
  expect(await screen.findByText('Câu trả lời đã lưu trong lịch sử.')).toBeInTheDocument()
})

// Câu tính thuế theo kỳ: khối cần bổ sung liệt kê số liệu theo thuế (period_tax.period_clarification)
const withFigures = (sessionId: string): ChatResponse => ({
  ...answered(sessionId),
  clarification: [
    'Để tính chính xác hơn, anh/chị có thể bổ sung:',
    '- Thuế GTGT: thuế GTGT đầu vào của hóa đơn mua dịch vụ (điện, nước…) trong kỳ;',
    '- Thuế TNCN: số thuế TNCN đã khấu trừ ngoài bảng lương trong kỳ (nếu có).'
  ].join(String.fromCharCode(10))
})

it('"Điền vào ô chat" puts the figures template in the composer; sending keeps only the filled lines', async () => {
  ai.sendChat.mockImplementation((body) => Promise.resolve(ok(withFigures(body.session_id))))
  renderPage()
  await waitFor(() => expect(sessionInUrl()).not.toBeNull())
  await ask('Thuế quý 3 phải nộp bao nhiêu?')
  await userEvent.click(await screen.findByRole('button', { name: 'Điền vào ô chat' }))
  const box = screen.getByRole('textbox', { name: 'Câu hỏi' })
  expect(box).toHaveValue(
    [
      'Bổ sung số liệu:',
      '- Thuế GTGT: thuế GTGT đầu vào của hóa đơn mua dịch vụ trong kỳ: ',
      '- Thuế TNCN: số thuế TNCN đã khấu trừ ngoài bảng lương trong kỳ: '
    ].join(String.fromCharCode(10))
  )
  expect(box).toHaveFocus()
  // Con trỏ đứng cuối mục đầu tiên: gõ số là điền đúng dòng đó
  const firstLine =
    'Bổ sung số liệu:'.length + 1 + '- Thuế GTGT: thuế GTGT đầu vào của hóa đơn mua dịch vụ trong kỳ: '.length
  await waitFor(() => expect((box as HTMLTextAreaElement).selectionStart).toBe(firstLine))
  await userEvent.keyboard('25 triệu{Enter}')
  await waitFor(() => expect(ai.sendChat).toHaveBeenCalledTimes(2))
  expect(ai.sendChat.mock.calls[1][0].question).toBe(
    ['Bổ sung số liệu:', '- Thuế GTGT: thuế GTGT đầu vào của hóa đơn mua dịch vụ trong kỳ: 25 triệu'].join(
      String.fromCharCode(10)
    )
  )
  expect(box).toHaveValue('')
})

it('sending an unfilled figures template sends nothing and keeps the text', async () => {
  ai.sendChat.mockImplementation((body) => Promise.resolve(ok(withFigures(body.session_id))))
  renderPage()
  await waitFor(() => expect(sessionInUrl()).not.toBeNull())
  await ask('Thuế quý 3 phải nộp bao nhiêu?')
  await userEvent.click(await screen.findByRole('button', { name: 'Điền vào ô chat' }))
  await userEvent.keyboard('{Enter}')
  expect(await screen.findByText('Anh/chị điền ít nhất một số liệu rồi gửi.')).toBeInTheDocument()
  expect(ai.sendChat).toHaveBeenCalledTimes(1)
  expect((screen.getByRole('textbox', { name: 'Câu hỏi' }) as HTMLTextAreaElement).value).toMatch(/^Bổ sung số liệu:/)
})
