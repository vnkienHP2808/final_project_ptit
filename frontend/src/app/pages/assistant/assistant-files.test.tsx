// Hỏi về file đính kèm (spec AI 2026-11-30-chat-file-attachments §5): 📎 cho mọi vai trò, file thành chip, mỗi câu hỏi
// gửi file_ids; "Nhập thành sản phẩm" dưới chip mới chạy luồng thẻ nhập sản phẩm (Đợt 5)
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders, type AxiosResponse } from 'axios'
import { MemoryRouter } from 'react-router-dom'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import { AuthContext } from '@/shared/context/AuthContext'
import aiService from '@/shared/services/ai.service'
import type { ChatFile, ChatResponse, ChatSessionDetail } from '@/shared/types/ai.type'
import type { RoleCode } from '@/shared/types/auth.type'
import type { ProductImportPreview } from '@/shared/types/product.type'
import AssistantConversation from './components/conversation'
import { resetImportCards } from './hooks/import-card-store'

vi.mock('@/shared/services/ai.service', () => ({
  default: {
    newIdempotencyKey: vi.fn(() => 'k'),
    sendChat: vi.fn(),
    streamChat: vi.fn(),
    listSessions: vi.fn(),
    getSession: vi.fn(),
    sendFeedback: vi.fn(),
    searchWeb: vi.fn(),
    deleteSession: vi.fn(),
    getCompany: vi.fn(() => Promise.reject(new Error('no profile'))),
    getMemory: vi.fn(() => Promise.reject(new Error('no memory'))),
    setMemoryEnabled: vi.fn(),
    editMemory: vi.fn(),
    deleteMemory: vi.fn(),
    clearMemory: vi.fn(),
    listProducts: vi.fn(),
    uploadChatFile: vi.fn(),
    deleteChatFile: vi.fn()
  },
  CHAT_TIMEOUT_MS: 65_000
}))

const products = vi.hoisted(() => ({
  downloadImportTemplate: vi.fn(),
  previewImport: vi.fn(),
  checkImport: vi.fn(),
  confirmImport: vi.fn()
}))
vi.mock('@/shared/services/product.service', () => ({ default: products }))

const ai = vi.mocked(aiService)

const chatFile = (id: string, name: string, pages: number | null = null): ChatFile => ({
  id,
  name,
  kind: 'text',
  pages,
  chars: 100,
  created_at: '2026-11-30T00:00:00Z'
})
const session = (files: ChatFile[]): ChatSessionDetail => ({
  session_id: 's1',
  title: 'Hợp đồng',
  status: 'active',
  messages: [],
  files
})
const answer: ChatResponse = {
  session_id: 's1',
  message_id: 'm1',
  answer: 'Thuế suất ghi trên hóa đơn là 8%. (theo file hoa-don.pdf)',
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
}
const aiError = (status: number, data: unknown) => {
  const config = { headers: new AxiosHeaders(), url: '/ai/chat/stream' }
  const response = { status, data, headers: {}, config, statusText: '' } as AxiosResponse
  return new AxiosError('Request failed', 'ERR_BAD_RESPONSE', config, null, response)
}
const photo: ProductImportPreview = {
  products: [
    {
      name: 'Nước suối',
      description: null,
      categoryName: 'Đồ uống',
      unit: 'chai',
      taxName: 'VAT 8%',
      variants: [
        {
          rowNumber: 1,
          sku: null,
          barcode: null,
          variantName: '500ml',
          costPrice: 4000,
          salePrice: 6000,
          minimumStock: 0
        }
      ]
    }
  ],
  errorRows: [],
  productCount: 1,
  variantCount: 1,
  errorCount: 0,
  columns: null,
  extracted: true
}

const renderChat = (roles: RoleCode[], loadHistory = false) => {
  const auth = {
    isLogin: true,
    user: { userId: 7, username: 'kt', fullName: 'Kế toán', phone: '', email: 'kt@example.test', roles },
    login: vi.fn(),
    logout: vi.fn(),
    clearSession: vi.fn()
  }
  return render(
    <MemoryRouter>
      <AuthContext.Provider value={auth}>
        <ToastProvider>
          <ConfirmProvider>
            <AssistantConversation variant='panel' sessionId='s1' loadHistory={loadHistory} />
          </ConfirmProvider>
        </ToastProvider>
      </AuthContext.Provider>
    </MemoryRouter>
  )
}

const attachButton = () => screen.getByRole('button', { name: /Đính kèm file để hỏi/ })
const fileInput = () => screen.getByLabelText('Chọn file để hỏi') as HTMLInputElement
const question = () => screen.getByRole('textbox', { name: 'Câu hỏi' })

beforeEach(() => {
  vi.clearAllMocks()
  resetImportCards()
})

it('kế toán cũng đính kèm được: chọn file thành chip, câu hỏi gửi file_ids và có nhãn tên file', async () => {
  const user = userEvent.setup()
  ai.uploadChatFile.mockResolvedValue({ data: chatFile('f1', 'hoa-don.pdf', 2) } as never)
  ai.streamChat.mockResolvedValue({ data: answer } as never)
  renderChat(['ACCOUNTANT'])

  await user.upload(fileInput(), new File(['x'], 'hoa-don.pdf'))
  expect(await screen.findByText(/hoa-don\.pdf · 2 trang/)).toBeInTheDocument()
  expect(ai.uploadChatFile).toHaveBeenCalledWith('s1', expect.any(File))
  expect(screen.queryByRole('button', { name: 'Nhập thành sản phẩm' })).toBeNull()

  await user.type(question(), 'Hóa đơn này ghi thuế 8% đúng chưa?{Enter}')
  await waitFor(() => expect(ai.streamChat).toHaveBeenCalled())
  expect(ai.streamChat.mock.calls[0][0].file_ids).toEqual(['f1'])
  const asked = screen.getByText('Hóa đơn này ghi thuế 8% đúng chưa?').closest('article') as HTMLElement
  expect(within(asked).getByText('hoa-don.pdf')).toBeInTheDocument()
  expect(products.previewImport).not.toHaveBeenCalled()
})

it('câu hỏi không có file thì không gửi file_ids', async () => {
  const user = userEvent.setup()
  ai.streamChat.mockResolvedValue({ data: answer } as never)
  renderChat(['ACCOUNTANT'])
  await user.type(question(), 'Thuế suất GTGT của nước suối?{Enter}')
  await waitFor(() => expect(ai.streamChat).toHaveBeenCalled())
  expect(ai.streamChat.mock.calls[0][0]).not.toHaveProperty('file_ids')
})

it('file sai loại bị chặn ở trình duyệt, không gửi lên AI', async () => {
  const user = userEvent.setup({ applyAccept: false })
  renderChat(['ACCOUNTANT'])
  await user.upload(fileInput(), new File(['x'], 'cu.doc'))
  expect(await screen.findByText(/Hãy lưu lại thành Word \(\.docx\)/)).toBeInTheDocument()
  expect(ai.uploadChatFile).not.toHaveBeenCalled()
  expect(fileInput().value).toBe('')
})

it('AI không đọc được thì chip đỏ kèm câu báo, gỡ được', async () => {
  const user = userEvent.setup()
  ai.uploadChatFile.mockRejectedValue(
    aiError(422, { code: 'attachment_empty', detail: 'Không đọc được chữ nào trong file.' })
  )
  renderChat(['ACCOUNTANT'])
  await user.upload(fileInput(), new File(['x'], 'trang.pdf'))
  expect(await screen.findByText('Không đọc được chữ nào trong file.')).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Gỡ trang.pdf' }))
  expect(screen.queryByText('Không đọc được chữ nào trong file.')).toBeNull()
  expect(ai.deleteChatFile).not.toHaveBeenCalled()
})

it('file còn đang đọc thì chưa gửi câu hỏi, giữ nguyên chữ đang gõ', async () => {
  const user = userEvent.setup()
  ai.uploadChatFile.mockReturnValue(new Promise(() => undefined) as never)
  renderChat(['ACCOUNTANT'])
  await user.upload(fileInput(), new File(['x'], 'scan.pdf'))
  expect(await screen.findByText('Đang đọc scan.pdf…')).toBeInTheDocument()
  await user.type(question(), 'Tổng tiền?{Enter}')
  expect(await screen.findByText(/đọc xong file/)).toBeInTheDocument()
  expect(ai.streamChat).not.toHaveBeenCalled()
  expect(question()).toHaveValue('Tổng tiền?')
})

it('chủ doanh nghiệp bấm Nhập thành sản phẩm dưới chip thì ra thẻ nhập như cũ', async () => {
  const user = userEvent.setup()
  ai.uploadChatFile.mockResolvedValue({ data: chatFile('f1', 'bang-gia.xlsx', 1) } as never)
  products.previewImport.mockResolvedValue({ data: { code: 200, message: 'OK', data: photo } })
  renderChat(['OWNER'])
  await user.upload(fileInput(), new File(['x'], 'bang-gia.xlsx'))
  await user.click(await screen.findByRole('button', { name: 'Nhập thành sản phẩm' }))
  expect(await screen.findByText('Đã đọc 1 sản phẩm')).toBeInTheDocument()
  expect(products.previewImport).toHaveBeenCalledWith(expect.any(File))
  expect(ai.streamChat).not.toHaveBeenCalled()
})

it('mở lại cuộc cũ thì dựng chip từ lịch sử, không có nút nhập vì không còn file gốc', async () => {
  ai.getSession.mockResolvedValue({ data: session([chatFile('f1', 'hop-dong.pdf', 3)]) } as never)
  renderChat(['OWNER'], true)
  expect(await screen.findByText(/hop-dong\.pdf · 3 trang/)).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Nhập thành sản phẩm' })).toBeNull()
})

it('AI báo attachment_not_found thì hiện câu báo và bỏ chip đã mất', async () => {
  const user = userEvent.setup()
  ai.getSession
    .mockResolvedValueOnce({ data: session([chatFile('f1', 'hop-dong.pdf', 3)]) } as never)
    .mockResolvedValueOnce({ data: session([]) } as never)
  ai.streamChat.mockRejectedValue(
    aiError(422, { code: 'attachment_not_found', detail: 'File đính kèm không còn, hãy đính kèm lại.' })
  )
  renderChat(['ACCOUNTANT'], true)
  expect(await screen.findByText(/hop-dong\.pdf/)).toBeInTheDocument()
  await user.type(question(), 'Còn dòng 3?{Enter}')
  expect(await screen.findByText('File đính kèm không còn, hãy đính kèm lại.')).toBeInTheDocument()
  // chip đã mất bị bỏ; nhãn dưới câu vừa gửi vẫn ghi file câu đó đã dùng
  await waitFor(() => expect(screen.queryByRole('button', { name: 'Gỡ hop-dong.pdf' })).toBeNull())
  expect(screen.queryByText(/hop-dong\.pdf · 3 trang/)).toBeNull()
  expect(ai.getSession).toHaveBeenCalledTimes(2)
})

it('đủ 3 file thì nút đính kèm khóa; đang chờ trả lời thì không gỡ được', async () => {
  const user = userEvent.setup()
  ai.getSession.mockResolvedValue({
    data: session([chatFile('f1', 'a.pdf'), chatFile('f2', 'b.pdf'), chatFile('f3', 'c.pdf')])
  } as never)
  ai.streamChat.mockReturnValue(new Promise(() => undefined) as never)
  renderChat(['ACCOUNTANT'], true)
  expect(await screen.findByText('a.pdf')).toBeInTheDocument()
  expect(attachButton()).toBeDisabled()
  expect(screen.getByRole('button', { name: 'Gỡ b.pdf' })).toBeEnabled()
  await user.type(question(), 'So sánh 3 file?{Enter}')
  await waitFor(() => expect(screen.getByRole('button', { name: 'Gỡ b.pdf' })).toBeDisabled())
  expect(ai.streamChat.mock.calls[0][0].file_ids).toEqual(['f1', 'f2', 'f3'])
})

it('gỡ chip đã đọc thì xóa file trên AI', async () => {
  const user = userEvent.setup()
  ai.getSession.mockResolvedValue({ data: session([chatFile('f1', 'hop-dong.pdf', 3)]) } as never)
  ai.deleteChatFile.mockResolvedValue({} as never)
  renderChat(['ACCOUNTANT'], true)
  await user.click(await screen.findByRole('button', { name: 'Gỡ hop-dong.pdf' }))
  expect(ai.deleteChatFile).toHaveBeenCalledWith('s1', 'f1')
  expect(screen.queryByText(/hop-dong\.pdf/)).toBeNull()
})
