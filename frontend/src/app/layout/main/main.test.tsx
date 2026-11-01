import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders, type AxiosResponse } from 'axios'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { ToastProvider } from '@/shared/design-system'
import aiService from '@/shared/services/ai.service'
import type { ChatResponse } from '@/shared/types/ai.type'
import MainLayout from './index'

vi.mock('@/shared/hook/useAuthenHook', () => ({
  default: () => ({
    user: { userId: 1, username: 'kho', fullName: 'Lê Văn Kho', roles: ['WAREHOUSE_STAFF'] },
    logout: vi.fn(),
    clearSession: vi.fn()
  })
}))

vi.mock('@/shared/services/ai.service', () => ({
  default: {
    newIdempotencyKey: vi.fn(() => 'key-1'),
    sendChat: vi.fn(),
    listSessions: vi.fn(),
    getSession: vi.fn(),
    sendFeedback: vi.fn(),
    listProducts: vi.fn()
  },
  CHAT_TIMEOUT_MS: 65_000
}))

const ai = vi.mocked(aiService)
const ok = <T,>(data: T) => ({ data }) as AxiosResponse<T>

const Where = () => {
  const { pathname, search } = useLocation()
  return <span data-testid='where'>{pathname + search}</span>
}

const renderAt = (path: string) =>
  render(
    <MemoryRouter initialEntries={[path]}>
      <ToastProvider>
        <Routes>
          <Route path='/' element={<MainLayout />}>
            <Route path='products' element={<p>Trang sản phẩm</p>} />
            <Route path='assistant' element={<p>Trang trợ lý</p>} />
          </Route>
        </Routes>
        <Where />
      </ToastProvider>
    </MemoryRouter>
  )

const panelAnswer = (sessionId: string): ChatResponse => ({
  session_id: sessionId,
  message_id: 'm-1',
  answer: 'Câu trả lời trong panel.',
  citations: [],
  confidence: 0.9,
  needs_expert: false,
  clarification: null,
  clarification_options: null,
  caveats: [],
  status: 'answered',
  error_code: null,
  citation_check: null,
  intent: 'tax_question',
  trace_id: 't',
  product_resolution: null
})

const PANEL = 'Trợ lý thuế & kế toán'

beforeEach(() => {
  vi.clearAllMocks()
  window.localStorage.clear()
  ai.sendChat.mockImplementation((body) => Promise.resolve(ok(panelAnswer(body.session_id))))
})

it('"Hỏi trợ lý" opens the right panel beside the page; Escape closes it', async () => {
  renderAt('/products')
  expect(screen.getByText('Trang sản phẩm')).toBeInTheDocument()
  expect(screen.queryByRole('region', { name: 'Trợ lý thuế & kế toán' })).toBeNull()

  await userEvent.click(screen.getByRole('button', { name: 'Hỏi trợ lý' }))
  const panel = screen.getByRole('region', { name: 'Trợ lý thuế & kế toán' })
  expect(panel).toHaveClass('sb-aipanel')
  // Panel nằm cạnh trang (đẩy, không phủ): trang vẫn hiển thị
  expect(screen.getByText('Trang sản phẩm')).toBeInTheDocument()

  await userEvent.type(screen.getByRole('textbox', { name: 'Câu hỏi' }), 'Sữa chịu thuế GTGT bao nhiêu?{Enter}')
  expect(await screen.findByText('Câu trả lời trong panel.')).toBeInTheDocument()
  expect(ai.sendChat.mock.calls[0][0].session_id).toMatch(/^[0-9a-f-]{36}$/)

  await userEvent.keyboard('{Escape}')
  expect(screen.queryByRole('region', { name: 'Trợ lý thuế & kế toán' })).toBeNull()
})

it('the button toggles the panel and the close button closes it', async () => {
  renderAt('/products')
  const toggle = screen.getByRole('button', { name: 'Hỏi trợ lý' })
  await userEvent.click(toggle)
  await userEvent.click(screen.getByRole('button', { name: 'Đóng' }))
  expect(screen.queryByRole('region', { name: 'Trợ lý thuế & kế toán' })).toBeNull()
  await userEvent.click(toggle)
  await userEvent.click(toggle)
  expect(screen.queryByRole('region', { name: 'Trợ lý thuế & kế toán' })).toBeNull()
})

it('expanding moves the same conversation to the assistant page and hides the panel there', async () => {
  renderAt('/products')
  await userEvent.click(screen.getByRole('button', { name: 'Hỏi trợ lý' }))
  await userEvent.type(screen.getByRole('textbox', { name: 'Câu hỏi' }), 'Câu hỏi{Enter}')
  await screen.findByText('Câu trả lời trong panel.')
  const sid = ai.sendChat.mock.calls[0][0].session_id

  await userEvent.click(screen.getByRole('button', { name: 'Mở trang Trợ lý' }))
  await waitFor(() => expect(screen.getByTestId('where')).toHaveTextContent(`/assistant?session=${sid}`))
  expect(screen.getByText('Trang trợ lý')).toBeInTheDocument()
  expect(screen.queryByRole('region', { name: 'Trợ lý thuế & kế toán' })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Hỏi trợ lý' })).toBeNull()
})

// ---- Sửa sau review Đợt 6 ----

it('the panel shows the offline state when the backend has no AI proxy (review 1)', async () => {
  const config = { headers: new AxiosHeaders(), url: '/ai/chat' }
  // Spring chưa có controller cho /api/ai/**: 404 với body mặc định, không có `code` của AI
  ai.sendChat.mockRejectedValue(
    new AxiosError('Request failed', 'ERR_BAD_REQUEST', config, null, {
      status: 404,
      data: { timestamp: 'x', status: 404, error: 'Not Found', path: '/api/ai/chat' },
      headers: {},
      config,
      statusText: ''
    } as AxiosResponse)
  )
  renderAt('/products')
  await userEvent.click(screen.getByRole('button', { name: 'Hỏi trợ lý' }))
  await userEvent.type(screen.getByRole('textbox', { name: 'Câu hỏi' }), 'Câu hỏi{Enter}')
  expect(await screen.findByText('Trợ lý AI chưa sẵn sàng')).toBeInTheDocument()
  const panel = screen.getByRole('region', { name: PANEL })
  expect(panel).toContainElement(screen.getByText('Trợ lý AI chưa sẵn sàng'))
  expect(within(panel).queryByRole('textbox', { name: 'Câu hỏi' })).toBeNull()
  // Vẫn đóng được panel
  await userEvent.click(within(panel).getByRole('button', { name: 'Đóng' }))
  expect(screen.queryByRole('region', { name: PANEL })).toBeNull()
})

it('closing the panel while waiting keeps the pending question, and the answer still shows after reopening (review 2)', async () => {
  let resolve!: () => void
  ai.sendChat.mockImplementation((body) => new Promise((r) => (resolve = () => r(ok(panelAnswer(body.session_id))))))
  renderAt('/products')
  const toggle = screen.getByRole('button', { name: 'Hỏi trợ lý' })
  await userEvent.click(toggle)
  await userEvent.type(screen.getByRole('textbox', { name: 'Câu hỏi' }), 'Câu đang chờ{Enter}')
  expect(screen.getByText('Đang tra cứu văn bản…')).toBeInTheDocument()

  await userEvent.click(screen.getByRole('button', { name: 'Đóng' }))
  expect(screen.queryByRole('region', { name: PANEL })).toBeNull()
  await userEvent.click(toggle)
  const panel = screen.getByRole('region', { name: PANEL })
  expect(within(panel).getByText('Câu đang chờ')).toBeVisible()
  expect(within(panel).getByText('Đang tra cứu văn bản…')).toBeVisible()

  // Câu trả lời về lúc panel đang đóng vẫn hiện khi mở lại
  await userEvent.click(screen.getByRole('button', { name: 'Đóng' }))
  await act(async () => resolve())
  await userEvent.click(toggle)
  const reopened = screen.getByRole('region', { name: PANEL })
  expect(await within(reopened).findByText('Câu trả lời trong panel.')).toBeVisible()
  expect(within(reopened).getByText('Câu đang chờ')).toBeVisible()
  expect(ai.sendChat).toHaveBeenCalledTimes(1)
})

it('"Mở trang Trợ lý" is disabled while a question is pending (review 2)', async () => {
  let resolve!: () => void
  ai.sendChat.mockImplementation((body) => new Promise((r) => (resolve = () => r(ok(panelAnswer(body.session_id))))))
  renderAt('/products')
  await userEvent.click(screen.getByRole('button', { name: 'Hỏi trợ lý' }))
  expect(screen.getByRole('button', { name: 'Mở trang Trợ lý' })).toBeEnabled()
  await userEvent.type(screen.getByRole('textbox', { name: 'Câu hỏi' }), 'Câu đang chờ{Enter}')
  expect(screen.getByRole('button', { name: 'Mở trang Trợ lý' })).toBeDisabled()
  await act(async () => resolve())
  await waitFor(() => expect(screen.getByRole('button', { name: 'Mở trang Trợ lý' })).toBeEnabled())
})

it('Escape closes the panel only when focus is inside the panel (review 2)', async () => {
  renderAt('/products')
  const toggle = screen.getByRole('button', { name: 'Hỏi trợ lý' })
  await userEvent.click(toggle)
  // Focus đang ở nút TopBar (ngoài panel): Esc không đóng panel
  expect(toggle).toHaveFocus()
  await userEvent.keyboard('{Escape}')
  expect(screen.getByRole('region', { name: PANEL })).toBeInTheDocument()

  await userEvent.click(screen.getByRole('textbox', { name: 'Câu hỏi' }))
  await userEvent.keyboard('{Escape}')
  expect(screen.queryByRole('region', { name: PANEL })).toBeNull()
})

it('below 1600 px the panel floats over the page under the TopBar; from 1600 px it sits beside the page (review 6)', async () => {
  renderAt('/products')
  await userEvent.click(screen.getByRole('button', { name: 'Hỏi trợ lý' }))
  const shell = screen.getByRole('region', { name: PANEL }).parentElement!
  // Dưới 1600 px: nổi bên phải, dưới TopBar, có bóng; không bóp cột nội dung
  expect(shell).toHaveClass(
    'fixed',
    'right-0',
    'bottom-0',
    'top-[var(--layout-topbar-h)]',
    'z-[var(--z-panel)]',
    'shadow-[var(--shadow-panel)]'
  )
  // Từ 1600 px: trở lại cột cạnh nội dung như trước
  expect(shell).toHaveClass('min-[1600px]:static', 'min-[1600px]:z-auto', 'min-[1600px]:shadow-none')
  expect(screen.getByRole('main')).not.toContainElement(shell)
})
