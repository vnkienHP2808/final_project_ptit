// Đợt 5 (spec 2026-11-27-product-import §9): nhập danh sách hàng từ ô chat của Trợ lý. Từ 30/11 (spec AI
// 2026-11-30-chat-file-attachments §5) 📎 đính kèm file để hỏi; "Nhập thành sản phẩm" dưới chip đưa file vào cùng
// import-preview của trang Sản phẩm, không vào graph hỏi đáp thuế
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent, { type UserEvent } from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import { AuthContext } from '@/shared/context/AuthContext'
import aiService from '@/shared/services/ai.service'
import type { RoleCode } from '@/shared/types/auth.type'
import type { ProductImportColumns, ProductImportPreview } from '@/shared/types/product.type'
import AssistantConversation from './components/conversation'
import { ERP_ACTION_EVENT } from './components/action-cards/erp-action-event'
import { resetImportCards } from './hooks/import-card-store'

vi.mock('@/shared/services/ai.service', () => ({
  default: {
    newIdempotencyKey: vi.fn(),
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

const svc = vi.hoisted(() => ({
  downloadImportTemplate: vi.fn(),
  previewImport: vi.fn(),
  checkImport: vi.fn(),
  confirmImport: vi.fn()
}))
vi.mock('@/shared/services/product.service', () => ({ default: svc }))

const ai = vi.mocked(aiService)

const reply = <T,>(data: T, message = 'OK') => ({ data: { code: 200, message, data } })
const apiError = (message: string) =>
  Promise.reject(
    Object.assign(new Error(message), { isAxiosError: true, response: { status: 400, data: { message } } })
  )

// Ảnh chụp bảng giá do AI đọc: bản xem trước sửa được (extracted)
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
        },
        {
          rowNumber: 2,
          sku: null,
          barcode: null,
          variantName: '1,5L',
          costPrice: 8000,
          salePrice: 11000,
          minimumStock: 0
        }
      ]
    }
  ],
  errorRows: [],
  productCount: 1,
  variantCount: 2,
  errorCount: 0,
  columns: null,
  extracted: true
}

const renderChat = (roles: RoleCode[] | null, loadHistory = false, userId = 7) => {
  const auth = {
    isLogin: roles !== null,
    user: roles
      ? { userId, username: 'kho', fullName: 'Nhân viên kho', phone: '', email: 'kho@example.test', roles }
      : null,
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

const attachButton = () => screen.queryByRole('button', { name: /Đính kèm file để hỏi/ })
const fileInput = () => screen.getByLabelText('Chọn file để hỏi') as HTMLInputElement
const importButtons = () => screen.queryAllByRole('button', { name: 'Nhập thành sản phẩm' })
/** Đính kèm như để hỏi, rồi bấm "Nhập thành sản phẩm" dưới chip vừa đọc xong */
const importFile = async (user: UserEvent, file: File) => {
  const before = importButtons().length
  await user.upload(fileInput(), file)
  await waitFor(() => expect(importButtons().length).toBe(before + 1))
  await user.click(importButtons()[before])
}
// hộp thoại thật, không phải khung chờ cùng tiêu đề hiện trong lúc tải chunk của hộp thoại
const importDialog = () =>
  waitFor(() => {
    const dialog = screen.getByRole('dialog', { name: 'Nhập sản phẩm từ file' })
    expect(within(dialog).queryByText('Đang mở…')).not.toBeInTheDocument()
    return dialog
  })

let uploads = 0
beforeEach(() => {
  vi.clearAllMocks()
  resetImportCards()
  ai.uploadChatFile.mockImplementation(
    (_sid: string, file: File) =>
      Promise.resolve({
        data: { id: `f${++uploads}`, name: file.name, kind: 'text', pages: 1, chars: 10, created_at: '' }
      }) as never
  )
})

it('mở rộng panel sang trang Trợ lý thì thẻ đang đọc vẫn còn và đọc xong ở trang', async () => {
  const user = userEvent.setup()
  let finish!: () => void
  svc.previewImport.mockImplementation(
    () =>
      new Promise((resolve) => {
        finish = () => resolve(reply(photo))
      })
  )
  const { unmount } = renderChat(['OWNER'])
  await importFile(user, new File(['x'], 'bang-gia.jpg', { type: 'image/jpeg' }))
  expect(await screen.findByText('Đang đọc file…')).toBeInTheDocument()

  // panel unmount, trang Trợ lý mount component mới cùng sessionId 's1'
  unmount()
  renderChat(['OWNER'])
  expect(screen.getByText('bang-gia.jpg')).toBeInTheDocument()
  expect(screen.getByText('Đang đọc file…')).toBeInTheDocument()
  await act(async () => finish())
  expect(await screen.findByText('Đã đọc 1 sản phẩm')).toBeInTheDocument()
})

it('đăng xuất rồi người khác đăng nhập trong cùng tab: không thấy thẻ đọc file của người trước', async () => {
  const user = userEvent.setup()
  svc.previewImport.mockResolvedValue(reply(photo))
  const { unmount } = renderChat(['OWNER'])
  await importFile(user, new File(['x'], 'bang-gia.jpg', { type: 'image/jpeg' }))
  expect(await screen.findByText('Đã đọc 1 sản phẩm')).toBeInTheDocument()

  // đăng xuất chỉ chuyển sang /login, không tải lại trang: kho thẻ ở mức module vẫn còn
  unmount()
  renderChat(['WAREHOUSE_STAFF'], false, 8)
  expect(screen.queryByText('bang-gia.jpg')).not.toBeInTheDocument()
  expect(screen.queryByText('Đã đọc 1 sản phẩm')).not.toBeInTheDocument()
})

it('mọi vai trò đính kèm được để hỏi; chỉ Chủ doanh nghiệp và Nhân viên kho thấy nút nhập dưới chip', async () => {
  const user = userEvent.setup()
  for (const roles of [['ACCOUNTANT'], ['SALES_STAFF'], ['HR_STAFF']] as RoleCode[][]) {
    const { unmount } = renderChat(roles)
    expect(attachButton()).toBeInTheDocument()
    await user.upload(fileInput(), new File(['x'], 'bang-gia.xlsx'))
    expect(await screen.findByText(/bang-gia\.xlsx/)).toBeInTheDocument()
    expect(importButtons()).toHaveLength(0)
    unmount()
  }
  for (const roles of [['OWNER'], ['WAREHOUSE_STAFF']] as RoleCode[][]) {
    const { unmount } = renderChat(roles)
    await user.upload(fileInput(), new File(['x'], 'bang-gia.xlsx'))
    expect(await screen.findByRole('button', { name: 'Nhập thành sản phẩm' })).toBeInTheDocument()
    unmount()
  }
})

it('đính kèm ảnh: đọc qua import-preview, không gửi vào chat; mở bảng xem trước, xác nhận thì báo trang Sản phẩm', async () => {
  const user = userEvent.setup()
  let finish!: () => void
  svc.previewImport.mockImplementation(
    () =>
      new Promise((resolve) => {
        finish = () => resolve(reply(photo))
      })
  )
  svc.confirmImport.mockImplementation(() =>
    Promise.resolve(reply({ createdCount: 1, skippedCount: 0, errors: [] }, 'Đã tạo 1 sản phẩm, bỏ qua 0 sản phẩm'))
  )
  const events: unknown[] = []
  const listen = (event: Event) => events.push((event as CustomEvent).detail)
  window.addEventListener(ERP_ACTION_EVENT, listen)
  renderChat(['WAREHOUSE_STAFF'])

  const question = screen.getByRole('textbox', { name: 'Câu hỏi' })
  await user.type(question, 'thuế nước suối')
  const file = new File(['x'], 'bang-gia.jpg', { type: 'image/jpeg' })
  await importFile(user, file)

  expect(await screen.findByText('Đang đọc file…')).toBeInTheDocument()
  expect(screen.getAllByText('bang-gia.jpg').length).toBeGreaterThan(0)
  expect(svc.previewImport).toHaveBeenCalledWith(file)
  await act(async () => finish())
  expect(await screen.findByText('Đã đọc 1 sản phẩm')).toBeInTheDocument()
  expect(screen.getByText(/Hợp lệ 1 sản phẩm \(2 biến thể\), lỗi 0 sản phẩm/)).toBeInTheDocument()
  // file không đi vào graph hỏi đáp; câu đang gõ còn nguyên
  expect(ai.streamChat).not.toHaveBeenCalled()
  expect(ai.sendChat).not.toHaveBeenCalled()
  expect(question).toHaveValue('thuế nước suối')

  await user.click(screen.getByRole('button', { name: 'Mở bảng xem trước' }))
  const dialog = await importDialog()
  expect(within(dialog).getByText('bang-gia.jpg')).toBeInTheDocument()
  expect(svc.previewImport).toHaveBeenCalledTimes(1)
  await user.click(within(dialog).getByRole('button', { name: 'Xác nhận nhập' }))
  await waitFor(() => expect(svc.confirmImport).toHaveBeenCalledWith(photo.products))
  // thẻ đổi trạng thái ngay khi hộp thoại còn mở: hộp thoại không bắt đầu lại, vẫn hiện kết quả
  expect(await within(dialog).findByText('Đã tạo 1 sản phẩm, bỏ qua 0 sản phẩm')).toBeInTheDocument()
  expect(events).toEqual([{ kind: 'import_products', id: expect.any(String) }])

  await user.click(within(dialog).getAllByRole('button', { name: 'Đóng' })[0])
  await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Nhập sản phẩm từ file' })).not.toBeInTheDocument())
  expect(screen.getByText('Đã xác nhận nhập file này')).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Mở lại' }))
  const again = await importDialog()
  expect(within(again).getByRole('button', { name: 'Xác nhận nhập' })).toBeDisabled()
  expect(within(again).getByRole('button', { name: 'Xem trước' })).toBeEnabled()
  window.removeEventListener(ERP_ACTION_EVENT, listen)
})

it('file sai loại bị chặn ngay; quá cỡ để nhập thì bấm nhập bị chặn; máy chủ báo lỗi thì Thử lại đọc lại', async () => {
  const user = userEvent.setup({ applyAccept: false })
  const message = 'Chưa đọc được file bằng AI, vui lòng thử lại sau hoặc dùng file Excel mẫu'
  svc.previewImport.mockImplementationOnce(() => apiError(message))
  svc.previewImport.mockImplementationOnce(() => Promise.resolve(reply(photo)))
  renderChat(['OWNER'])

  await user.upload(fileInput(), new File(['x'], 'cu.doc'))
  expect(await screen.findByText(/^Chưa đọc được file \.doc\. Hãy lưu lại thành Word/)).toBeInTheDocument()
  expect(fileInput().value).toBe('')
  expect(ai.uploadChatFile).not.toHaveBeenCalled()
  // hỏi được tới 10 MB, nhập sản phẩm từ CSV chỉ tới 1 MB: chặn lúc bấm nhập
  await importFile(user, new File([new Uint8Array(1024 * 1024 + 1)], 'lon.csv'))
  expect(await screen.findByText('File Excel/CSV tối đa 1 MB')).toBeInTheDocument()
  expect(svc.previewImport).not.toHaveBeenCalled()
  expect(screen.queryByText('Đang đọc file…')).not.toBeInTheDocument()

  // cùng input vẫn chọn tiếp được (giá trị input được xóa sau mỗi lần chọn)
  await importFile(user, new File(['x'], 'scan.pdf'))
  // user-event luôn bắn change nên phần trên qua cả khi không xóa; trình duyệt thật bỏ qua change khi chọn lại đúng file đó
  expect(fileInput().value).toBe('')
  expect(await screen.findByText(message)).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Thử lại' }))
  expect(await screen.findByText('Đã đọc 1 sản phẩm')).toBeInTheDocument()
  expect(svc.previewImport).toHaveBeenCalledTimes(2)
})

it('xác nhận bị lỗi (vd SKU vừa bị dùng): thẻ không báo đã nhập, mở lại phải Xem trước để kiểm tra', async () => {
  const user = userEvent.setup()
  svc.previewImport.mockImplementation(() => Promise.resolve(reply(photo)))
  svc.confirmImport.mockImplementation(() => apiError('SKU NS-500 đã được dùng cho sản phẩm khác'))
  renderChat(['WAREHOUSE_STAFF'])

  await importFile(user, new File(['x'], 'bang-gia.jpg'))
  await user.click(await screen.findByRole('button', { name: 'Mở bảng xem trước' }))
  const dialog = await importDialog()
  await user.click(within(dialog).getByRole('button', { name: 'Xác nhận nhập' }))
  await waitFor(() => expect(svc.confirmImport).toHaveBeenCalledTimes(1))
  expect(await within(dialog).findByText(/^SKU NS-500 đã được dùng cho sản phẩm khác/)).toBeInTheDocument()

  await user.click(within(dialog).getAllByRole('button', { name: 'Đóng' })[0])
  await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Nhập sản phẩm từ file' })).not.toBeInTheDocument())
  expect(screen.queryByText('Đã xác nhận nhập file này')).not.toBeInTheDocument()
  expect(screen.getByText('Lần xác nhận trước bị lỗi')).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Mở lại' }))
  const again = await importDialog()
  expect(within(again).getByRole('button', { name: 'Xác nhận nhập' })).toBeDisabled()
  expect(within(again).getByRole('button', { name: 'Xem trước' })).toBeEnabled()
})

it('Excel chưa nhận ra đủ cột: thẻ báo thiếu cột, hộp thoại mở sẵn bảng ghép cột', async () => {
  const user = userEvent.setup()
  const columns: ProductImportColumns = {
    source: 'AI',
    headerIndex: 0,
    headerRowNumber: 1,
    headers: ['Mặt hàng', 'Đơn giá'],
    columns: { name: 0 },
    missing: ['salePrice'],
    fields: [
      { key: 'name', label: 'Tên sản phẩm', required: true },
      { key: 'salePrice', label: 'Giá bán', required: true }
    ]
  }
  svc.previewImport.mockImplementation(() =>
    Promise.resolve(reply({ products: [], errorRows: [], productCount: 0, variantCount: 0, errorCount: 0, columns }))
  )
  renderChat(['WAREHOUSE_STAFF'])

  await importFile(user, new File(['x'], 'hang.xlsx'))
  expect(
    await screen.findByText('Thiếu cột: Giá bán. Mở bảng xem trước để chọn cột rồi bấm Xem trước.')
  ).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Mở bảng xem trước' }))
  const dialog = await importDialog()
  expect(
    within(dialog).getByText('Chưa nhận ra cột: Giá bán. Chọn cột ở bảng bên dưới rồi bấm Xem trước')
  ).toBeInTheDocument()
  expect(within(dialog).getByRole('button', { name: 'Xem trước' })).toBeEnabled()
  expect(within(dialog).getByRole('button', { name: 'Xác nhận nhập' })).toBeDisabled()
})

it('đang tải cuộc trò chuyện cũ thì khóa nút đính kèm, để chip của cuộc cũ về trước', async () => {
  let fail!: (error: Error) => void
  vi.mocked(aiService.getSession).mockReturnValueOnce(new Promise((_, reject) => (fail = reject)))
  renderChat(['OWNER'], true)

  expect(await screen.findByText('Đang tải cuộc trò chuyện…')).toBeInTheDocument()
  expect(attachButton()).toBeDisabled()

  await act(async () => fail(new Error('mất mạng')))
  await waitFor(() => expect(screen.queryByText('Đang tải cuộc trò chuyện…')).not.toBeInTheDocument())
  expect(attachButton()).toBeEnabled()
})
