// Hộp thoại nhập sản phẩm từ Excel/CSV (spec 2026-11-27-product-import §5.7): mock productService, bọc ToastProvider.
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ToastProvider } from '@/shared/design-system'
import type { ProductImportColumns, ProductImportPreview } from '@/shared/types/product.type'
import ProductImportModal from './index'

const svc = vi.hoisted(() => ({
  getImportOptions: vi.fn(),
  downloadImportTemplate: vi.fn(),
  previewImport: vi.fn(),
  checkImport: vi.fn(),
  confirmImport: vi.fn()
}))

vi.mock('@/shared/services/product.service', () => ({ default: svc }))

const ok = <T,>(data: T, message = 'OK') => Promise.resolve({ data: { code: 200, message, data } })
// Lỗi dạng axios để getErrorMessage lấy được câu tiếng Việt của backend
const apiError = (message: string) =>
  Promise.reject(
    Object.assign(new Error(message), { isAxiosError: true, response: { status: 400, data: { message } } })
  )

const preview: ProductImportPreview = {
  products: [
    {
      name: 'Nước suối',
      description: null,
      categoryName: 'Đồ uống',
      unit: 'chai',
      taxName: 'VAT 8%',
      variants: [
        {
          rowNumber: 2,
          sku: 'NS-500',
          barcode: null,
          variantName: '500ml',
          costPrice: 4000,
          salePrice: 6000,
          minimumStock: 0
        },
        {
          rowNumber: 3,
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
  errorRows: [
    { rowNumbers: [4, 6], productName: 'Bánh quy', message: 'Cùng tên sản phẩm nhưng khác đơn vị tính: hộp / gói' }
  ],
  productCount: 1,
  variantCount: 2,
  errorCount: 1,
  columns: null
}

beforeEach(() => vi.clearAllMocks())

it('không nhận .doc, báo lỗi máy chủ, xem trước rồi xác nhận thì tạo sản phẩm và tải lại danh sách', async () => {
  const user = userEvent.setup({ applyAccept: false })
  const onImported = vi.fn()
  svc.previewImport.mockImplementationOnce(() => apiError('Không tìm thấy cột: Giá bán. Tải file mẫu để xem tên cột'))
  svc.previewImport.mockImplementationOnce(() => ok(preview))
  svc.confirmImport.mockImplementation(() =>
    ok({ createdCount: 1, skippedCount: 0, errors: [] }, 'Đã tạo 1 sản phẩm, bỏ qua 0 sản phẩm')
  )
  render(
    <ToastProvider>
      <ProductImportModal open onClose={vi.fn()} onImported={onImported} />
    </ToastProvider>
  )

  const dialog = await screen.findByRole('dialog', { name: 'Nhập sản phẩm từ file' })
  const input = dialog.querySelector('input[type=file]') as HTMLInputElement
  // ô chọn file hiện cả .doc để chọn nhầm Word cũ thì được báo cách lưu lại (FileUpload chặn file ngoài accept bằng câu chung)
  expect(input).toHaveAttribute('accept', '.xlsx,.xls,.csv,.txt,.md,.docx,.pdf,.jpg,.jpeg,.jfif,.png,.doc')

  // Word 97-2003 (.doc) chưa đọc được: chặn ngay ở FE, báo lưu lại thành .docx (cùng câu với Java và Trợ lý)
  await user.upload(input, new File(['a'], 'bang-gia.doc', { type: 'application/msword' }))
  expect(
    await screen.findByText(/File Word cũ \(\.doc\) chưa đọc được\. Trong Word chọn Lưu thành → Word Document/)
  ).toBeInTheDocument()
  expect(within(dialog).queryByText(/không đúng định dạng/)).not.toBeInTheDocument()
  expect(within(dialog).getByRole('button', { name: 'Xem trước' })).toBeDisabled()
  // loại file khác vẫn bị FileUpload chặn bằng câu chung
  await user.upload(input, new File(['a'], 'bang-gia.zip', { type: 'application/zip' }))
  expect(within(dialog).getByRole('alert')).toHaveTextContent('bang-gia.zip: không đúng định dạng')

  const xlsx = new File(['a'], 'bang-gia.xlsx', {
    type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
  })
  await user.upload(input, xlsx)
  await user.click(within(dialog).getByRole('button', { name: 'Xem trước' }))
  expect(await screen.findByText('Không tìm thấy cột: Giá bán. Tải file mẫu để xem tên cột')).toBeInTheDocument()
  expect(svc.previewImport).toHaveBeenCalledWith(xlsx, undefined)
  expect(within(dialog).getByRole('button', { name: 'Xác nhận nhập' })).toBeDisabled()

  await user.click(within(dialog).getByRole('button', { name: 'Xem trước' }))
  expect(await within(dialog).findByText('Hợp lệ 1 sản phẩm (2 biến thể), lỗi 1 sản phẩm')).toBeInTheDocument()
  expect(within(dialog).getByText('NS-500')).toBeInTheDocument()
  // SKU dòng 3 và mã vạch cả hai dòng để trống: Java tự sinh khi lưu
  expect(within(dialog).getAllByText('Tự sinh')).toHaveLength(3)
  expect(within(dialog).getByText(/11\.000/)).toBeInTheDocument()
  expect(within(dialog).getByText('4, 6')).toBeInTheDocument()
  expect(within(dialog).getByText('Cùng tên sản phẩm nhưng khác đơn vị tính: hộp / gói')).toBeInTheDocument()

  await user.click(within(dialog).getByRole('button', { name: 'Xác nhận nhập' }))
  await waitFor(() => expect(svc.confirmImport).toHaveBeenCalledWith(preview.products))
  expect(await within(dialog).findByText('Đã tạo 1 sản phẩm, bỏ qua 0 sản phẩm')).toBeInTheDocument()
  expect(onImported).toHaveBeenCalledTimes(1)
  // đã tạo xong thì không cho bấm lại (bấm lại sẽ báo trùng tên)
  expect(within(dialog).getByRole('button', { name: 'Xác nhận nhập' })).toBeDisabled()
})

it('xác nhận lỗi (hết giờ chờ, trùng) thì bỏ bản xem trước, bắt xem trước lại và tải lại danh sách', async () => {
  const user = userEvent.setup({ applyAccept: false })
  const onImported = vi.fn()
  svc.previewImport.mockImplementation(() => ok(preview))
  svc.confirmImport.mockImplementation(() => apiError('Không kết nối được máy chủ. Vui lòng thử lại.'))
  render(
    <ToastProvider>
      <ProductImportModal open onClose={vi.fn()} onImported={onImported} />
    </ToastProvider>
  )
  const dialog = await screen.findByRole('dialog', { name: 'Nhập sản phẩm từ file' })
  const input = dialog.querySelector('input[type=file]') as HTMLInputElement
  await user.upload(input, new File(['a'], 'bang-gia.xlsx'))
  await user.click(within(dialog).getByRole('button', { name: 'Xem trước' }))
  await within(dialog).findByText('NS-500')

  await user.click(within(dialog).getByRole('button', { name: 'Xác nhận nhập' }))

  // máy chủ có thể vẫn tạo xong sau khi FE hết giờ chờ: không cho bấm lại trên bản cũ, xem trước lại sẽ báo trùng tên
  expect(await within(dialog).findByText(/Bấm Xem trước để kiểm tra lại/)).toBeInTheDocument()
  expect(within(dialog).queryByText('NS-500')).toBeNull()
  expect(within(dialog).getByRole('button', { name: 'Xác nhận nhập' })).toBeDisabled()
  expect(onImported).toHaveBeenCalledTimes(1)
})

it('đang xác nhận thì khóa chọn file, Xem trước và Đóng để không lấy lại bản xem trước cũ', async () => {
  const user = userEvent.setup({ applyAccept: false })
  const onClose = vi.fn()
  svc.previewImport.mockImplementation(() => ok(preview))
  svc.confirmImport.mockImplementation(() => new Promise(() => {}))
  render(
    <ToastProvider>
      <ProductImportModal open onClose={onClose} onImported={vi.fn()} />
    </ToastProvider>
  )
  const dialog = await screen.findByRole('dialog', { name: 'Nhập sản phẩm từ file' })
  const input = dialog.querySelector('input[type=file]') as HTMLInputElement
  await user.upload(input, new File(['a'], 'bang-gia.xlsx'))
  await user.click(within(dialog).getByRole('button', { name: 'Xem trước' }))
  await within(dialog).findByText('NS-500')

  await user.click(within(dialog).getByRole('button', { name: 'Xác nhận nhập' }))

  expect(within(dialog).getByRole('button', { name: 'Xem trước' })).toBeDisabled()
  expect(input).toBeDisabled()
  for (const close of within(dialog).queryAllByRole('button', { name: 'Đóng' })) {
    expect(close).toBeDisabled()
  }
  await user.keyboard('{Escape}')
  expect(onClose).not.toHaveBeenCalled()
})

it('không tạo được sản phẩm nào thì báo lỗi, không báo thành công', async () => {
  const user = userEvent.setup({ applyAccept: false })
  svc.previewImport.mockImplementation(() => ok(preview))
  svc.confirmImport.mockImplementation(() =>
    ok(
      {
        createdCount: 0,
        skippedCount: 1,
        errors: [{ rowNumbers: [2, 3], productName: 'Nước suối', message: 'Đã có sản phẩm cùng tên' }]
      },
      'Đã tạo 0 sản phẩm, bỏ qua 1 sản phẩm'
    )
  )
  render(
    <ToastProvider>
      <ProductImportModal open onClose={vi.fn()} onImported={vi.fn()} />
    </ToastProvider>
  )
  const dialog = await screen.findByRole('dialog', { name: 'Nhập sản phẩm từ file' })
  const input = dialog.querySelector('input[type=file]') as HTMLInputElement
  await user.upload(input, new File(['a'], 'bang-gia.xlsx'))
  await user.click(within(dialog).getByRole('button', { name: 'Xem trước' }))
  await within(dialog).findByText('NS-500')

  await user.click(within(dialog).getByRole('button', { name: 'Xác nhận nhập' }))

  // toast nằm ngoài hộp thoại: toast lỗi có role alert, toast thành công có role status
  const toasts = (role: 'alert' | 'status') =>
    screen
      .queryAllByRole(role)
      .filter((el) => !dialog.contains(el) && el.textContent?.includes('Đã tạo 0 sản phẩm, bỏ qua 1 sản phẩm'))
  await waitFor(() => expect(toasts('alert')).toHaveLength(1))
  expect(toasts('status')).toHaveLength(0)
  // kết quả trong hộp thoại vẫn hiện, tông cảnh báo
  expect(within(dialog).getByText('Đã tạo 0 sản phẩm, bỏ qua 1 sản phẩm')).toBeInTheDocument()
})

it('file Excel/CSV lớn hơn 1 MB bị chặn trước khi gửi, PDF và ảnh tới 10 MB thì nhận', async () => {
  const user = userEvent.setup({ applyAccept: false })
  render(
    <ToastProvider>
      <ProductImportModal open onClose={vi.fn()} onImported={vi.fn()} />
    </ToastProvider>
  )
  const dialog = await screen.findByRole('dialog', { name: 'Nhập sản phẩm từ file' })
  const input = dialog.querySelector('input[type=file]') as HTMLInputElement

  await user.upload(input, new File([new Uint8Array(1024 * 1024 + 1)], 'lon.xlsx'))
  expect(await screen.findByText('File Excel/CSV tối đa 1 MB')).toBeInTheDocument()
  expect(within(dialog).getByRole('button', { name: 'Xem trước' })).toBeDisabled()

  await user.upload(input, new File([new Uint8Array(2 * 1024 * 1024)], 'bang-gia.pdf'))
  expect(within(dialog).getByRole('button', { name: 'Xem trước' })).toBeEnabled()

  await user.upload(input, new File([new Uint8Array(3 * 1024 * 1024)], 'anh-chup.jpg'))
  expect(within(dialog).getByRole('button', { name: 'Xem trước' })).toBeEnabled()

  await user.upload(input, new File([new Uint8Array(10 * 1024 * 1024 + 1)], 'to.pdf'))
  expect(within(dialog).getByRole('alert')).toHaveTextContent('to.pdf: tệp vượt quá 10 MB')
  expect(svc.previewImport).not.toHaveBeenCalled()
})

const aiColumns: ProductImportColumns = {
  source: 'AI',
  headerIndex: 1,
  headerRowNumber: 2,
  headers: ['Tên SP', 'Đơn vị', 'VAT(%)', 'Giá mua vào', 'Giá niêm yết'],
  columns: { NAME: 0, UNIT: 1, TAX: 2, COST_PRICE: 3, SALE_PRICE: 4 },
  missing: [],
  fields: [
    { key: 'NAME', label: 'Tên sản phẩm', required: true },
    { key: 'UNIT', label: 'Đơn vị tính', required: true },
    { key: 'TAX', label: 'Thuế GTGT', required: true },
    { key: 'COST_PRICE', label: 'Giá nhập', required: true },
    { key: 'SALE_PRICE', label: 'Giá bán', required: true },
    { key: 'DESCRIPTION', label: 'Mô tả', required: false }
  ]
}

// chọn file như các test cũ: input file nằm trong hộp thoại
const pickFile = async (user: ReturnType<typeof userEvent.setup>, name = 'bang-gia.csv') => {
  const file = new File(['x'], name)
  const dialog = await screen.findByRole('dialog', { name: 'Nhập sản phẩm từ file' })
  await user.upload(dialog.querySelector('input[type=file]') as HTMLInputElement, file)
  return file
}

it('AI ghép cột: hiện bảng ghép cột; đổi cột thì bỏ bản xem trước cũ, xem trước lại gửi cột đã chọn', async () => {
  const user = userEvent.setup({ applyAccept: false })
  svc.previewImport.mockImplementation(() => ok({ ...preview, columns: aiColumns }))
  render(
    <ToastProvider>
      <ProductImportModal open onClose={vi.fn()} onImported={vi.fn()} />
    </ToastProvider>
  )
  const file = await pickFile(user)
  await user.click(screen.getByRole('button', { name: 'Xem trước' }))

  expect(await screen.findByText(/AI đã ghép cột/)).toBeInTheDocument()
  expect(screen.getByText('Dòng tiêu đề: dòng 2')).toBeInTheDocument()
  expect(screen.getByText(/^Bỏ qua dòng 1 phía trên dòng tiêu đề/)).toBeInTheDocument()
  const sale = screen.getByLabelText('Giá bán *')
  expect(sale).toHaveDisplayValue('Cột E: Giá niêm yết')
  expect(screen.getByRole('button', { name: 'Xác nhận nhập' })).toBeEnabled()

  await user.selectOptions(screen.getByLabelText('Mô tả'), 'Cột B: Đơn vị')
  await user.selectOptions(screen.getByLabelText('Đơn vị tính *'), 'Không dùng')
  expect(screen.getByRole('button', { name: 'Xác nhận nhập' })).toBeDisabled()
  expect(screen.queryByText('Nước suối')).not.toBeInTheDocument()

  await user.click(screen.getByRole('button', { name: 'Xem trước' }))
  expect(svc.previewImport).toHaveBeenLastCalledWith(file, {
    headerIndex: 1,
    columns: { NAME: 0, TAX: 2, COST_PRICE: 3, SALE_PRICE: 4, DESCRIPTION: 1 }
  })
})

const renderModal = () =>
  render(
    <ToastProvider>
      <ProductImportModal open onClose={vi.fn()} onImported={vi.fn()} />
    </ToastProvider>
  )

it('tắt đọc file bằng AI: mô tả và gợi ý không nói AI đọc .md, .docx, PDF, ảnh', async () => {
  svc.getImportOptions.mockImplementation(() => ok({ aiEnabled: false }))
  renderModal()
  expect(await screen.findByText(/Đọc file bằng AI đang tắt nên tên cột phải giống file mẫu/)).toBeInTheDocument()
  expect(screen.getByText('Excel/CSV, .txt dạng bảng tối đa 1 MB')).toBeInTheDocument()
  expect(screen.queryByText(/do AI đọc/)).not.toBeInTheDocument()
  expect(screen.queryByText(/ảnh \.jpg\/\.png tối đa 10 MB/)).not.toBeInTheDocument()
  expect(svc.getImportOptions).toHaveBeenCalledTimes(1)
})

it('bật AI, hoặc chưa hỏi được Java: mô tả như cũ (Java vẫn báo đúng khi xem trước)', async () => {
  svc.getImportOptions.mockImplementation(() => ok({ aiEnabled: true }))
  const { unmount } = renderModal()
  await waitFor(() => expect(svc.getImportOptions).toHaveBeenCalled())
  expect(await screen.findByText(/do AI đọc/)).toBeInTheDocument()
  unmount()

  svc.getImportOptions.mockImplementation(() => apiError('Không kết nối được máy chủ'))
  renderModal()
  await waitFor(() => expect(svc.getImportOptions).toHaveBeenCalledTimes(2))
  expect(await screen.findByText(/do AI đọc/)).toBeInTheDocument()
  expect(screen.getByText('Excel/CSV tối đa 1 MB; .md, .docx, PDF, ảnh .jpg/.png tối đa 10 MB')).toBeInTheDocument()
  expect(screen.queryByText(/Đọc file bằng AI đang tắt/)).not.toBeInTheDocument()
})

it('bảng ghép cột báo các dòng phía trên dòng tiêu đề bị bỏ qua', async () => {
  const user = userEvent.setup({ applyAccept: false })
  svc.previewImport.mockImplementation(() =>
    ok({ ...preview, columns: { ...aiColumns, headerIndex: 3, headerRowNumber: 4 } })
  )
  renderModal()
  await pickFile(user)
  await user.click(screen.getByRole('button', { name: 'Xem trước' }))
  expect(await screen.findByText(/^Bỏ qua dòng 1–3 phía trên dòng tiêu đề/)).toBeInTheDocument()
})

it('dòng tiêu đề ở dòng 1 thì không báo bỏ qua dòng nào', async () => {
  const user = userEvent.setup({ applyAccept: false })
  svc.previewImport.mockImplementation(() =>
    ok({ ...preview, columns: { ...aiColumns, headerIndex: 0, headerRowNumber: 1 } })
  )
  renderModal()
  await pickFile(user)
  await user.click(screen.getByRole('button', { name: 'Xem trước' }))
  expect(await screen.findByText('Dòng tiêu đề: dòng 1')).toBeInTheDocument()
  expect(screen.queryByText(/^Bỏ qua dòng/)).not.toBeInTheDocument()
})

it('còn trường chưa có cột: báo trường thiếu, không cho xác nhận; xem trước lại lỗi vẫn giữ bảng ghép cột', async () => {
  const user = userEvent.setup({ applyAccept: false })
  const missing = { ...aiColumns, columns: { NAME: 0, UNIT: 1, TAX: 2, SALE_PRICE: 4 }, missing: ['Giá nhập'] }
  svc.previewImport.mockImplementationOnce(() =>
    ok({ products: [], errorRows: [], productCount: 0, variantCount: 0, errorCount: 0, columns: missing })
  )
  svc.previewImport.mockImplementationOnce(() => apiError('Cột D được chọn cho cả Giá nhập và Giá bán'))
  render(
    <ToastProvider>
      <ProductImportModal open onClose={vi.fn()} onImported={vi.fn()} />
    </ToastProvider>
  )
  await pickFile(user)
  await user.click(screen.getByRole('button', { name: 'Xem trước' }))

  expect(
    await screen.findByText('Chưa nhận ra cột: Giá nhập. Chọn cột ở bảng bên dưới rồi bấm Xem trước')
  ).toBeInTheDocument()
  expect(screen.getByLabelText('Giá nhập *')).toHaveDisplayValue('Không dùng')
  expect(screen.getByRole('button', { name: 'Xác nhận nhập' })).toBeDisabled()
  expect(screen.queryByText(/Hợp lệ 0 sản phẩm/)).not.toBeInTheDocument()

  await user.selectOptions(screen.getByLabelText('Giá nhập *'), 'Cột E: Giá niêm yết')
  await user.click(screen.getByRole('button', { name: 'Xem trước' }))
  expect(await screen.findByText('Cột D được chọn cho cả Giá nhập và Giá bán')).toBeInTheDocument()
  expect(screen.getByLabelText('Giá nhập *')).toHaveDisplayValue('Cột E: Giá niêm yết')
})

it('đổi file thì bỏ bảng ghép cột, lần xem trước sau không gửi cột cũ', async () => {
  const user = userEvent.setup({ applyAccept: false })
  svc.previewImport.mockImplementation(() => ok({ ...preview, columns: aiColumns }))
  render(
    <ToastProvider>
      <ProductImportModal open onClose={vi.fn()} onImported={vi.fn()} />
    </ToastProvider>
  )
  await pickFile(user)
  await user.click(screen.getByRole('button', { name: 'Xem trước' }))
  expect(await screen.findByText(/AI đã ghép cột/)).toBeInTheDocument()

  const second = await pickFile(user)
  expect(screen.queryByText(/AI đã ghép cột/)).not.toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Xem trước' }))
  expect(svc.previewImport).toHaveBeenLastCalledWith(second, undefined)
})

it('đóng hộp thoại khi đang xem trước rồi mở lại: kết quả của lần cũ về sau không hiện, không xác nhận được', async () => {
  const user = userEvent.setup({ applyAccept: false })
  let answer: (value: unknown) => void = () => undefined
  svc.previewImport.mockImplementationOnce(
    () =>
      new Promise((resolve) => {
        answer = resolve
      })
  )
  const modal = (open: boolean) => (
    <ToastProvider>
      <ProductImportModal open={open} onClose={vi.fn()} onImported={vi.fn()} />
    </ToastProvider>
  )
  const view = render(modal(true))
  await pickFile(user)
  await user.click(screen.getByRole('button', { name: 'Xem trước' }))
  view.rerender(modal(false))
  view.rerender(modal(true))
  answer({ data: { code: 200, message: 'OK', data: preview } })
  await new Promise((resolve) => setTimeout(resolve, 0))

  expect(screen.queryByText(/Hợp lệ 1 sản phẩm/)).not.toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Xác nhận nhập' })).toBeDisabled()
  expect(screen.getByRole('button', { name: 'Xem trước' })).not.toHaveAttribute('aria-busy', 'true')
})

const extractedPreview: ProductImportPreview = {
  products: [
    {
      name: 'Nước suối Lavie',
      description: null,
      categoryName: null,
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
  errorRows: [
    {
      rowNumbers: [2],
      productName: 'Bánh quy bơ',
      message: 'Thiếu thuế GTGT',
      draft: {
        name: 'Bánh quy bơ',
        description: null,
        categoryName: null,
        unit: 'hộp',
        taxName: '',
        variants: [
          {
            rowNumber: 2,
            sku: null,
            barcode: null,
            variantName: 'Tiêu chuẩn',
            costPrice: null,
            salePrice: 28000,
            minimumStock: null
          }
        ]
      }
    },
    {
      rowNumbers: [3, 4],
      productName: 'Kẹo',
      message: 'Cùng tên sản phẩm nhưng khác đơn vị tính: gói / hộp',
      draft: null
    }
  ],
  productCount: 1,
  variantCount: 1,
  errorCount: 2,
  columns: null,
  extracted: true
}

it('file AI đọc: bảng sửa được; sửa thì khóa Xác nhận tới khi Kiểm tra lại, kiểm lại gửi bản đã sửa', async () => {
  const user = userEvent.setup({ applyAccept: false })
  svc.previewImport.mockImplementation(() => ok(extractedPreview))
  svc.checkImport.mockImplementation(() => ok({ ...extractedPreview, errorRows: [], errorCount: 0 }))
  svc.confirmImport.mockImplementation(() => ok({ createdCount: 1, skippedCount: 0, errors: [] }, 'Đã tạo 1 sản phẩm'))
  render(
    <ToastProvider>
      <ProductImportModal open onClose={vi.fn()} onImported={vi.fn()} />
    </ToastProvider>
  )
  await pickFile(user, 'bang-gia.pdf')
  await user.click(screen.getByRole('button', { name: 'Xem trước' }))

  expect(await screen.findByText(/AI đọc file nên có thể sai/)).toBeInTheDocument()
  expect(screen.getByLabelText('Giá bán dòng 1')).toHaveValue('6.000')
  expect(screen.getByText('Thiếu thuế GTGT')).toBeInTheDocument()
  expect(screen.getByText('Cùng tên sản phẩm nhưng khác đơn vị tính: gói / hộp')).toBeInTheDocument()
  const confirm = screen.getByRole('button', { name: 'Xác nhận nhập' })
  expect(confirm).toBeEnabled()
  // còn sản phẩm lỗi: kiểm lại được ngay (vd vừa tạo nhóm hàng trong ERP), không cần sửa bảng
  expect(screen.getByRole('button', { name: 'Kiểm tra lại' })).toBeEnabled()

  await user.type(screen.getByLabelText('Giá nhập dòng 2'), '20.000đ')
  expect(screen.getByLabelText('Giá nhập dòng 2')).toHaveValue('20.000đ')
  expect(confirm).toBeDisabled()
  expect(screen.getByText('Đã sửa bảng. Bấm Kiểm tra lại trước khi xác nhận')).toBeInTheDocument()

  await user.type(screen.getByLabelText('Thuế cho dòng còn trống'), '8%')
  await user.click(screen.getByRole('button', { name: 'Điền thuế' }))
  expect(screen.getByLabelText('Thuế dòng 2')).toHaveValue('8%')
  expect(screen.getByLabelText('Thuế dòng 1')).toHaveValue('VAT 8%')

  await user.click(screen.getByRole('button', { name: 'Kiểm tra lại' }))
  const sent = svc.checkImport.mock.calls[0][0]
  expect(sent).toHaveLength(2)
  expect(sent[1]).toMatchObject({
    name: 'Bánh quy bơ',
    taxName: '8%',
    variants: [{ costPrice: 20000, salePrice: 28000 }]
  })
  await waitFor(() => expect(confirm).toBeEnabled())
  await user.click(confirm)
  expect(svc.confirmImport).toHaveBeenCalledWith(extractedPreview.products)
})

it('file Excel thường không hiện bảng sửa và nút Kiểm tra lại', async () => {
  const user = userEvent.setup({ applyAccept: false })
  svc.previewImport.mockImplementation(() => ok({ ...preview, extracted: false }))
  render(
    <ToastProvider>
      <ProductImportModal open onClose={vi.fn()} onImported={vi.fn()} />
    </ToastProvider>
  )
  await pickFile(user)
  await user.click(screen.getByRole('button', { name: 'Xem trước' }))
  expect(await screen.findByText(/Hợp lệ 1 sản phẩm/)).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Kiểm tra lại' })).not.toBeInTheDocument()
  expect(screen.queryByLabelText('Giá bán dòng 2')).not.toBeInTheDocument()
})

it('kiểm lại không làm mất lỗi gộp không có bản nháp; sửa được nhóm hàng và biến thể', async () => {
  const user = userEvent.setup({ applyAccept: false })
  svc.previewImport.mockImplementation(() => ok(extractedPreview))
  // Java chỉ kiểm các bản nháp FE gửi: lỗi gộp (không có bản nháp) không có trong kết quả kiểm lại
  svc.checkImport.mockImplementation(() => ok({ ...extractedPreview, errorRows: [], errorCount: 0 }))
  render(
    <ToastProvider>
      <ProductImportModal open onClose={vi.fn()} onImported={vi.fn()} />
    </ToastProvider>
  )
  await pickFile(user, 'bang-gia.pdf')
  await user.click(screen.getByRole('button', { name: 'Xem trước' }))
  await screen.findByText(/AI đọc file nên có thể sai/)

  await user.type(screen.getByLabelText('Nhóm hàng dòng 2'), 'Bánh kẹo')
  await user.clear(screen.getByLabelText('Biến thể dòng 2'))
  await user.type(screen.getByLabelText('Biến thể dòng 2'), 'Hộp 400g')
  await user.click(screen.getByRole('button', { name: 'Kiểm tra lại' }))

  expect(svc.checkImport.mock.calls[0][0][1]).toMatchObject({
    categoryName: 'Bánh kẹo',
    variants: [{ variantName: 'Hộp 400g' }]
  })
  expect(await screen.findByText('Hợp lệ 1 sản phẩm (1 biến thể), lỗi 1 sản phẩm')).toBeInTheDocument()
  expect(screen.getByText('Cùng tên sản phẩm nhưng khác đơn vị tính: gói / hộp')).toBeInTheDocument()
})

it('mở từ Trợ lý với file đã đọc: hiện ngay bản xem trước, không đọc lại; bản đã nhập thì chỉ chọn sẵn file', async () => {
  const file = new File(['x'], 'bang-gia.xlsx')
  const { rerender } = render(
    <ToastProvider>
      <ProductImportModal open seed={{ file, preview }} onClose={vi.fn()} onImported={vi.fn()} />
    </ToastProvider>
  )
  const dialog = await screen.findByRole('dialog', { name: 'Nhập sản phẩm từ file' })
  expect(within(dialog).getByText('Hợp lệ 1 sản phẩm (2 biến thể), lỗi 1 sản phẩm')).toBeInTheDocument()
  expect(within(dialog).getByText('bang-gia.xlsx')).toBeInTheDocument()
  expect(within(dialog).getByRole('button', { name: 'Xác nhận nhập' })).toBeEnabled()
  expect(svc.previewImport).not.toHaveBeenCalled()

  // seed mới khi đang mở (thẻ đã xác nhận nhập): bắt đầu lại từ seed mới, chỉ còn file
  rerender(
    <ToastProvider>
      <ProductImportModal open seed={{ file, preview: null }} onClose={vi.fn()} onImported={vi.fn()} />
    </ToastProvider>
  )
  expect(within(dialog).queryByText('Hợp lệ 1 sản phẩm (2 biến thể), lỗi 1 sản phẩm')).not.toBeInTheDocument()
  expect(within(dialog).getByText('bang-gia.xlsx')).toBeInTheDocument()
  expect(within(dialog).getByRole('button', { name: 'Xác nhận nhập' })).toBeDisabled()
  expect(within(dialog).getByRole('button', { name: 'Xem trước' })).toBeEnabled()
})

it('ô giá đọc số như Java: "2.55" là 2,55 chứ không thành 255; đang gõ "2," không bị đổi; chữ không phải số thì đỏ ô', async () => {
  const user = userEvent.setup({ applyAccept: false })
  svc.previewImport.mockImplementation(() => ok(extractedPreview))
  // Java chỉ kiểm lại bản nháp gửi lên: lỗi gộp không có bản nháp ("Kẹo") không có trong kết quả, FE tự giữ lại
  const checked = { ...extractedPreview, errorRows: extractedPreview.errorRows.filter((row) => row.draft) }
  svc.checkImport.mockImplementation(() => ok(checked))
  render(
    <ToastProvider>
      <ProductImportModal open onClose={vi.fn()} onImported={vi.fn()} />
    </ToastProvider>
  )
  await pickFile(user, 'bang-gia.pdf')
  await user.click(screen.getByRole('button', { name: 'Xem trước' }))
  const cost = await screen.findByLabelText('Giá nhập dòng 2')

  await user.type(cost, '2,')
  expect(cost).toHaveValue('2,')
  await user.type(cost, '5')
  expect(cost).toHaveValue('2,5')
  await user.clear(cost)
  await user.type(cost, '2.55')
  expect(cost).toHaveValue('2.55')
  expect(cost).not.toHaveAttribute('aria-invalid')

  await user.click(screen.getByRole('button', { name: 'Kiểm tra lại' }))
  expect(svc.checkImport.mock.calls[0][0][1].variants[0].costPrice).toBe(2.55)
  // Java trả lại bản nháp có giá nhập trống: ô hiện theo giá trị mới, không giữ chữ cũ
  await waitFor(() => expect(screen.getByLabelText('Giá nhập dòng 2')).toHaveValue(''))

  await user.type(screen.getByLabelText('Giá nhập dòng 2'), 'abc')
  expect(screen.getByLabelText('Giá nhập dòng 2')).toHaveAttribute('aria-invalid', 'true')
})

it('ô giá: giá âm Java trả về hiện "−5.000" không đỏ; đang gõ "1.200.000" không đỏ, rời ô khi còn dở thì đỏ; bảng sửa mở hộp thoại rộng', async () => {
  const user = userEvent.setup({ applyAccept: false })
  const negative = {
    ...extractedPreview,
    errorRows: extractedPreview.errorRows.map((row) =>
      row.draft
        ? {
            ...row,
            message: 'Giá nhập không được âm',
            draft: { ...row.draft, variants: row.draft.variants.map((v) => ({ ...v, costPrice: -5000 })) }
          }
        : row
    )
  }
  svc.previewImport.mockImplementation(() => ok(negative))
  svc.checkImport.mockImplementation(() =>
    ok({ ...extractedPreview, errorRows: extractedPreview.errorRows.filter((row) => row.draft) })
  )
  render(
    <ToastProvider>
      <ProductImportModal open onClose={vi.fn()} onImported={vi.fn()} />
    </ToastProvider>
  )
  await pickFile(user, 'bang-gia.pdf')
  await user.click(screen.getByRole('button', { name: 'Xem trước' }))
  const cost = await screen.findByLabelText('Giá nhập dòng 2')
  expect(cost).toHaveValue('−5.000')
  expect(cost).not.toHaveAttribute('aria-invalid')
  expect(document.querySelector('.sb-dialog--xl')).not.toBeNull()

  await user.clear(cost)
  await user.type(cost, '1.200.')
  expect(cost).not.toHaveAttribute('aria-invalid')
  await user.type(cost, '000')
  expect(cost).toHaveValue('1.200.000')
  await user.click(screen.getByRole('button', { name: 'Kiểm tra lại' }))
  expect(svc.checkImport.mock.calls[0][0][1].variants[0].costPrice).toBe(1200000)

  await waitFor(() => expect(screen.getByLabelText('Giá nhập dòng 2')).toHaveValue(''))
  await user.type(screen.getByLabelText('Giá nhập dòng 2'), '1.200.')
  await user.tab()
  expect(screen.getByLabelText('Giá nhập dòng 2')).toHaveAttribute('aria-invalid', 'true')
})

const twoVariants = (message: string): ProductImportPreview => ({
  ...extractedPreview,
  products: [],
  errorRows: [
    {
      rowNumbers: [5, 6],
      productName: 'Sữa',
      message,
      draft: {
        name: 'Sữa',
        description: null,
        categoryName: null,
        unit: 'hộp',
        taxName: '',
        variants: [5, 6].map((rowNumber) => ({
          rowNumber,
          sku: null,
          barcode: null,
          variantName: `Loại ${rowNumber}`,
          costPrice: rowNumber === 5 ? 7000 : null,
          salePrice: 9000,
          minimumStock: null
        }))
      }
    }
  ],
  productCount: 0,
  variantCount: 0,
  errorCount: 1
})

it('lỗi của sản phẩm hiện một lần ở dòng đầu, lỗi của một biến thể hiện ở đúng dòng đó', async () => {
  const user = userEvent.setup({ applyAccept: false })
  svc.previewImport.mockImplementation(() => ok(twoVariants('Thiếu thuế GTGT; Dòng 6: thiếu giá nhập')))
  render(
    <ToastProvider>
      <ProductImportModal open onClose={vi.fn()} onImported={vi.fn()} />
    </ToastProvider>
  )
  await pickFile(user, 'bang-gia.pdf')
  await user.click(screen.getByRole('button', { name: 'Xem trước' }))
  await screen.findByText(/AI đọc file nên có thể sai/)

  expect(screen.getAllByText('Thiếu thuế GTGT')).toHaveLength(1)
  expect(screen.getAllByText('Dòng 6: thiếu giá nhập')).toHaveLength(1)
  expect(screen.queryByText('Thiếu thuế GTGT; Dòng 6: thiếu giá nhập')).not.toBeInTheDocument()
})

it('Kiểm tra lại gộp hai sản phẩm cùng tên: báo đã gộp, Hoàn tác gộp trả bảng về như trước lần kiểm', async () => {
  const user = userEvent.setup({ applyAccept: false })
  const second = { ...extractedPreview.products[0], name: 'Nước suối Lavie 1L' }
  second.variants = [{ ...second.variants[0], rowNumber: 2, variantName: '1L' }]
  svc.previewImport.mockImplementation(() =>
    ok({ ...extractedPreview, products: [extractedPreview.products[0], second], errorRows: [], errorCount: 0 })
  )
  const merged = {
    ...extractedPreview.products[0],
    variants: [...extractedPreview.products[0].variants, second.variants[0]]
  }
  svc.checkImport.mockImplementation(() =>
    ok({ ...extractedPreview, products: [merged], errorRows: [], errorCount: 0, variantCount: 2 })
  )
  render(
    <ToastProvider>
      <ProductImportModal open onClose={vi.fn()} onImported={vi.fn()} />
    </ToastProvider>
  )
  await pickFile(user, 'bang-gia.pdf')
  await user.click(screen.getByRole('button', { name: 'Xem trước' }))
  const name2 = await screen.findByLabelText('Tên sản phẩm dòng 2')
  await user.clear(name2)
  await user.type(name2, 'Nước suối Lavie')
  await user.click(screen.getByRole('button', { name: 'Kiểm tra lại' }))
  expect(svc.checkImport.mock.calls[0][0]).toHaveLength(2)

  const undo = await screen.findByRole('button', { name: 'Hoàn tác gộp' })
  expect(screen.getByText(/Đã gộp các dòng cùng tên/)).toBeInTheDocument()
  await user.click(undo)
  expect(screen.queryByRole('button', { name: 'Hoàn tác gộp' })).not.toBeInTheDocument()
  expect(screen.getByText('Đã sửa bảng. Bấm Kiểm tra lại trước khi xác nhận')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Xác nhận nhập' })).toBeDisabled()

  // bảng về như lúc trước lần kiểm: hai sản phẩm, đổi tên dòng 2 không đổi dòng 1
  await user.clear(screen.getByLabelText('Tên sản phẩm dòng 2'))
  await user.type(screen.getByLabelText('Tên sản phẩm dòng 2'), 'Nước suối Lavie 1,5L')
  expect(screen.getByLabelText('Tên sản phẩm dòng 1')).toHaveValue('Nước suối Lavie')
  await user.click(screen.getByRole('button', { name: 'Kiểm tra lại' }))
  expect(svc.checkImport.mock.calls[1][0]).toHaveLength(2)
})

it('ô tên sản phẩm xuống dòng theo chữ thay vì cắt tên dài; Enter không xuống dòng, dán nhiều dòng thì nối lại', async () => {
  const user = userEvent.setup({ applyAccept: false })
  svc.previewImport.mockImplementation(() => ok(extractedPreview))
  svc.checkImport.mockImplementation(() =>
    ok({ ...extractedPreview, errorRows: extractedPreview.errorRows.filter((row) => row.draft) })
  )
  render(
    <ToastProvider>
      <ProductImportModal open onClose={vi.fn()} onImported={vi.fn()} />
    </ToastProvider>
  )
  await pickFile(user, 'bang-gia.pdf')
  await user.click(screen.getByRole('button', { name: 'Xem trước' }))
  const name = await screen.findByLabelText('Tên sản phẩm dòng 2')
  expect(name.tagName).toBe('TEXTAREA')
  // trình duyệt gạch đỏ chữ tiếng Việt trong ô nhiều dòng
  expect(name).toHaveAttribute('spellcheck', 'false')

  await user.clear(name)
  await user.type(name, 'Bánh quy bơ Danisa{Enter} hộp thiếc')
  expect(name).toHaveValue('Bánh quy bơ Danisa hộp thiếc')
  await user.clear(name)
  await user.paste('Nước giặt OMO\nMatic cửa trước')
  expect(name).toHaveValue('Nước giặt OMO Matic cửa trước')
  await user.click(screen.getByRole('button', { name: 'Kiểm tra lại' }))
  expect(svc.checkImport.mock.calls[0][0][1].name).toBe('Nước giặt OMO Matic cửa trước')
})
