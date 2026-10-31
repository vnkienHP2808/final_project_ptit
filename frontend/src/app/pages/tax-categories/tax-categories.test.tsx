// Test trang Mức thuế VAT: mock service và quyền, bọc ToastProvider + ConfirmProvider giống Root.tsx
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import type { RoleCode } from '@/shared/types/auth.type'
import type { ProductSummary } from '@/shared/types/product.type'
import type { TaxCategory } from '@/shared/types/tax-category.type'
import TaxCategoriesPage from './index'

const svc = vi.hoisted(() => ({
  getList: vi.fn(),
  create: vi.fn(),
  update: vi.fn(),
  remove: vi.fn(),
  setTaxForProducts: vi.fn(),
  getProducts: vi.fn()
}))
const auth = vi.hoisted(() => ({ roles: ['OWNER'] as RoleCode[] }))

vi.mock('@/shared/services/tax-category.service', () => ({
  default: {
    getList: svc.getList,
    create: svc.create,
    update: svc.update,
    remove: svc.remove,
    setTaxForProducts: svc.setTaxForProducts
  }
}))
vi.mock('@/shared/services/product.service', () => ({ default: { getList: svc.getProducts } }))
vi.mock('@/shared/hook/useAuthenHook', () => ({ default: () => ({ user: { roles: auth.roles } }) }))

// Ngày xa để trạng thái hiệu lực không phụ thuộc ngày chạy test
const CATEGORIES: TaxCategory[] = [
  {
    id: 1,
    name: 'VAT 8%',
    rate: 8,
    effectiveFrom: '2020-01-01',
    effectiveTo: null,
    description: 'Giảm thuế theo nghị quyết'
  },
  {
    id: 2,
    name: 'VAT 10% mới',
    rate: 10,
    effectiveFrom: '2099-01-01',
    effectiveTo: '2099-12-31',
    description: null
  },
  {
    id: 3,
    name: 'VAT 5% cũ',
    rate: 5,
    effectiveFrom: '2020-01-01',
    effectiveTo: '2021-12-31',
    description: null
  }
]

const PRODUCTS: ProductSummary[] = [
  { productId: 11, name: 'Sữa tươi', unit: 'hộp', taxName: 'VAT 10%' },
  { productId: 12, name: 'Bánh quy', unit: 'gói', taxName: null },
  { productId: 13, name: 'Nước suối', unit: 'chai', taxName: null }
]

const ok = <T,>(data: T, message = 'OK') => Promise.resolve({ data: { code: 200, message, data } })
// Lỗi dạng axios để getErrorMessage lấy được câu tiếng Việt của backend
const apiError = (message: string) =>
  Promise.reject(
    Object.assign(new Error(message), { isAxiosError: true, response: { status: 400, data: { message } } })
  )

const renderPage = () =>
  render(
    <ToastProvider>
      <ConfirmProvider>
        <TaxCategoriesPage />
      </ConfirmProvider>
    </ToastProvider>
  )

const rowOf = async (text: string) => (await screen.findByText(text)).closest('tr') as HTMLElement

const openCreateForm = async () => {
  renderPage()
  await rowOf('VAT 8%')
  await userEvent.click(screen.getByRole('button', { name: 'Thêm mức thuế' }))
  return screen.findByRole('dialog', { name: 'Thêm mức thuế mới' })
}

const field = (dialog: HTMLElement, label: RegExp) => within(dialog).getByLabelText(label)

beforeEach(() => {
  vi.clearAllMocks()
  auth.roles = ['OWNER']
  svc.getList.mockImplementation(() => ok({ content: CATEGORIES, totalElements: 23, totalPages: 3 }))
  svc.getProducts.mockImplementation(() => ok({ content: PRODUCTS, totalElements: 3, totalPages: 1 }))
})

describe('danh sách và quyền', () => {
  it('hiện dữ liệu, trạng thái, thống kê và đủ nút ghi khi có quyền', async () => {
    renderPage()
    const row = await rowOf('VAT 8%')
    expect(within(row).getByText('8%')).toBeInTheDocument()
    expect(within(row).getByText('Đang hiệu lực')).toBeInTheDocument()
    expect(within(row).getByText('01/01/2020')).toBeInTheDocument()
    expect(within(row).getByText('Không giới hạn')).toBeInTheDocument()
    expect(within(row).getByText('Giảm thuế theo nghị quyết')).toBeInTheDocument()
    expect(within(await rowOf('VAT 10% mới')).getByText('Sắp hiệu lực')).toBeInTheDocument()
    expect(within(await rowOf('VAT 5% cũ')).getByText('Đã hết hiệu lực')).toBeInTheDocument()
    expect(within(await rowOf('VAT 5% cũ')).getByText('31/12/2021')).toBeInTheDocument()

    expect(within(row).getByRole('button', { name: 'Sửa mức thuế' })).toBeInTheDocument()
    expect(within(row).getByRole('button', { name: 'Gán mức thuế cho sản phẩm' })).toBeEnabled()
    expect(within(row).getByRole('button', { name: 'Xóa mức thuế' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Thêm mức thuế' })).toBeInTheDocument()
    expect(screen.queryByText('Bạn đang xem ở chế độ chỉ đọc')).not.toBeInTheDocument()

    // Thống kê: tổng lấy từ totalElements, số theo trạng thái tính từ danh sách 50 mức thuế
    expect(svc.getList).toHaveBeenCalledWith(0, 10)
    expect(svc.getList).toHaveBeenCalledWith(0, 50)
    const statOf = (label: string) => screen.getByText(label, { selector: '.sb-stat__label' }).closest('.sb-stat')
    await waitFor(() => expect(statOf('Tổng mức thuế')).toHaveTextContent('23'))
    expect(statOf('Đang hiệu lực')).toHaveTextContent('1')
    expect(statOf('Sắp hiệu lực')).toHaveTextContent('1')
    expect(statOf('Đã hết hiệu lực')).toHaveTextContent('1')
  })

  it('chỉ gán được mức thuế đang hiệu lực', async () => {
    renderPage()
    const upcoming = await rowOf('VAT 10% mới')
    expect(
      within(upcoming).getByRole('button', { name: 'Chỉ gán được mức thuế đang hiệu lực trong hôm nay' })
    ).toBeDisabled()
  })

  it('người chỉ đọc thấy cảnh báo và không thấy nút ghi', async () => {
    auth.roles = ['WAREHOUSE_STAFF']
    renderPage()
    await rowOf('VAT 8%')
    expect(screen.getByText('Bạn đang xem ở chế độ chỉ đọc')).toBeInTheDocument()
    expect(
      screen.getByText('Chỉ Kế toán hoặc Chủ doanh nghiệp được thêm, sửa, xóa và gán mức thuế cho sản phẩm.')
    ).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Thêm mức thuế' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Sửa mức thuế' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Xóa mức thuế' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Gán mức thuế cho sản phẩm' })).not.toBeInTheDocument()
    expect(screen.queryByRole('columnheader', { name: 'Thao tác' })).not.toBeInTheDocument()
  })

  it('bảng trống: chỉ người có quyền mới thấy nút thêm mức thuế đầu tiên', async () => {
    svc.getList.mockImplementation(() => ok({ content: [], totalElements: 0, totalPages: 0 }))
    auth.roles = ['WAREHOUSE_STAFF']
    const { unmount } = renderPage()
    expect(await screen.findByText('Chưa có mức thuế nào được tạo')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Thêm mức thuế đầu tiên' })).not.toBeInTheDocument()
    unmount()
    auth.roles = ['ACCOUNTANT']
    renderPage()
    expect(await screen.findByRole('button', { name: 'Thêm mức thuế đầu tiên' })).toBeInTheDocument()
  })

  it('phân trang và đổi số dòng gọi lại API đúng tham số', async () => {
    renderPage()
    await rowOf('VAT 8%')
    await userEvent.click(screen.getByRole('button', { name: '2' }))
    await waitFor(() => expect(svc.getList).toHaveBeenLastCalledWith(1, 10))
    await userEvent.selectOptions(screen.getByLabelText('Số dòng mỗi trang'), '20')
    await waitFor(() => expect(svc.getList).toHaveBeenLastCalledWith(0, 20))
  })

  it('lỗi tải danh sách hiện thông báo và nút Thử lại', async () => {
    svc.getList.mockImplementationOnce(() => apiError('Mất kết nối máy chủ'))
    renderPage()
    expect(await screen.findByText('Không tải được danh sách mức thuế')).toBeInTheDocument()
    expect(screen.getByText('Mất kết nối máy chủ')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Thử lại' }))
    expect(await rowOf('VAT 8%')).toBeInTheDocument()
  })
})

describe('form mức thuế', () => {
  it('bỏ trống báo lỗi bắt buộc như cũ và không gửi', async () => {
    const dialog = await openCreateForm()
    await userEvent.clear(field(dialog, /^Bắt đầu hiệu lực/))
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo mức thuế' }))
    expect(await within(dialog).findByText('Vui lòng nhập tên mức thuế')).toBeInTheDocument()
    expect(within(dialog).getByText('Vui lòng nhập thuế suất')).toBeInTheDocument()
    expect(within(dialog).getByText('Vui lòng chọn ngày bắt đầu hiệu lực')).toBeInTheDocument()

    // Tên chỉ có khoảng trắng vẫn bị coi là trống
    await userEvent.type(field(dialog, /^Tên mức thuế/), '   ')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo mức thuế' }))
    expect(await within(dialog).findByText('Vui lòng nhập tên mức thuế')).toBeInTheDocument()
    expect(svc.create).not.toHaveBeenCalled()
  })

  it('thuế suất ngoài khoảng 0–100 báo đúng câu cũ', async () => {
    const dialog = await openCreateForm()
    await userEvent.type(field(dialog, /^Tên mức thuế/), 'VAT thử')
    const rate = field(dialog, /^Thuế suất/)

    await userEvent.type(rate, '150')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo mức thuế' }))
    expect(await within(dialog).findByText('Thuế suất không được lớn hơn 100%')).toBeInTheDocument()

    await userEvent.clear(rate)
    await userEvent.type(rate, '-1')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo mức thuế' }))
    expect(await within(dialog).findByText('Thuế suất không được nhỏ hơn 0%')).toBeInTheDocument()
    expect(svc.create).not.toHaveBeenCalled()
  })

  it('thuế suất gõ sai thì báo lỗi và chặn lưu, không lưu thành trống', async () => {
    const dialog = await openCreateForm()
    await userEvent.type(field(dialog, /^Tên mức thuế/), 'VAT thử')
    const rate = field(dialog, /^Thuế suất/)
    await userEvent.type(rate, '8abc')
    await userEvent.tab()
    expect(await within(dialog).findByText('Giá trị không hợp lệ')).toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo mức thuế' }))
    expect(within(dialog).getByText('Giá trị không hợp lệ')).toBeInTheDocument()
    expect(within(dialog).queryByText('Vui lòng nhập thuế suất')).not.toBeInTheDocument()
    expect(svc.create).not.toHaveBeenCalled()

    // Enter ngay trong ô sai cũng không gửi được
    await userEvent.type(rate, '{Enter}')
    expect(svc.create).not.toHaveBeenCalled()

    // Sửa lại đúng thì lỗi gỡ và lưu được
    svc.create.mockImplementation(() => ok(CATEGORIES[0], 'Tạo mức thuế thành công'))
    await userEvent.clear(rate)
    await userEvent.type(rate, '7,5')
    await userEvent.tab()
    expect(within(dialog).queryByText('Giá trị không hợp lệ')).not.toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo mức thuế' }))
    await waitFor(() => expect(svc.create).toHaveBeenCalledTimes(1))
    expect(svc.create.mock.calls[0][0].rate).toBe(7.5)
  })

  it('tạo mới gửi payload giữ định dạng ngày YYYY-MM-DD', async () => {
    svc.create.mockImplementation(() => ok(CATEGORIES[0], 'Tạo mức thuế thành công'))
    const dialog = await openCreateForm()
    await userEvent.type(field(dialog, /^Tên mức thuế/), '  VAT 8% – 2026 ')
    await userEvent.type(field(dialog, /^Thuế suất/), '8')
    const from = field(dialog, /^Bắt đầu hiệu lực/)
    await userEvent.clear(from)
    await userEvent.type(from, '01/07/2026')
    await userEvent.type(field(dialog, /^Kết thúc hiệu lực/), '31/12/2026')
    await userEvent.type(field(dialog, /^Mô tả/), ' Theo nghị định mới ')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo mức thuế' }))

    await waitFor(() =>
      expect(svc.create).toHaveBeenCalledWith({
        name: 'VAT 8% – 2026',
        rate: 8,
        effectiveFrom: '2026-07-01',
        effectiveTo: '2026-12-31',
        description: 'Theo nghị định mới'
      })
    )
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Thêm mức thuế mới' })).not.toBeInTheDocument())
    expect(await screen.findByText('Tạo mức thuế thành công')).toBeInTheDocument()
  })

  it('chọn nhanh thuế suất điền thuế suất và tên khi tên trống', async () => {
    svc.create.mockImplementation(() => ok(CATEGORIES[0], 'Tạo mức thuế thành công'))
    const dialog = await openCreateForm()
    await userEvent.click(within(dialog).getByRole('button', { name: '10%' }))
    expect(field(dialog, /^Thuế suất/)).toHaveValue('10')
    expect(field(dialog, /^Tên mức thuế/)).toHaveValue('VAT 10%')
    // Đã có tên thì giữ nguyên tên
    await userEvent.click(within(dialog).getByRole('button', { name: '5%' }))
    expect(field(dialog, /^Thuế suất/)).toHaveValue('5')
    expect(field(dialog, /^Tên mức thuế/)).toHaveValue('VAT 10%')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo mức thuế' }))
    await waitFor(() => expect(svc.create).toHaveBeenCalledTimes(1))
    expect(svc.create.mock.calls[0][0]).toMatchObject({ name: 'VAT 10%', rate: 5, effectiveTo: null })
    // Ngày bắt đầu mặc định là hôm nay, gửi dạng YYYY-MM-DD
    expect(svc.create.mock.calls[0][0].effectiveFrom).toMatch(/^\d{4}-\d{2}-\d{2}$/)
  })

  it('ngày kết thúc trước ngày bắt đầu báo đúng câu cũ', async () => {
    const dialog = await openCreateForm()
    await userEvent.type(field(dialog, /^Tên mức thuế/), 'VAT thử')
    await userEvent.type(field(dialog, /^Thuế suất/), '8')
    const from = field(dialog, /^Bắt đầu hiệu lực/)
    await userEvent.clear(from)
    await userEvent.type(from, '01/07/2026')
    await userEvent.type(field(dialog, /^Kết thúc hiệu lực/), '30/06/2026')
    await userEvent.tab()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo mức thuế' }))
    expect(await within(dialog).findByText('Ngày kết thúc phải sau hoặc bằng ngày bắt đầu')).toBeInTheDocument()
    expect(svc.create).not.toHaveBeenCalled()

    // Lùi ngày bắt đầu về trước thì hết lỗi, không phải gõ lại ngày kết thúc (review Đợt 4 #3)
    await userEvent.clear(from)
    await userEvent.type(from, '01/06/2026')
    await userEvent.tab()
    svc.create.mockImplementation(() => ok(CATEGORIES[0], 'Tạo mức thuế thành công'))
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo mức thuế' }))
    await waitFor(() =>
      expect(svc.create).toHaveBeenCalledWith(
        expect.objectContaining({ effectiveFrom: '2026-06-01', effectiveTo: '2026-06-30' })
      )
    )
  })

  it('ngày gõ sai thì báo lỗi và chặn lưu', async () => {
    const dialog = await openCreateForm()
    await userEvent.type(field(dialog, /^Tên mức thuế/), 'VAT thử')
    await userEvent.type(field(dialog, /^Thuế suất/), '8')
    await userEvent.type(field(dialog, /^Kết thúc hiệu lực/), '31/02/2026')
    await userEvent.tab()
    expect(await within(dialog).findByText('Ngày không hợp lệ, nhập theo dạng DD/MM/YYYY')).toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo mức thuế' }))
    expect(within(dialog).getByText('Ngày không hợp lệ, nhập theo dạng DD/MM/YYYY')).toBeInTheDocument()
    expect(svc.create).not.toHaveBeenCalled()

    const from = field(dialog, /^Bắt đầu hiệu lực/)
    await userEvent.clear(from)
    await userEvent.type(from, '99/99/2026')
    await userEvent.tab()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo mức thuế' }))
    expect(within(dialog).getAllByText('Ngày không hợp lệ, nhập theo dạng DD/MM/YYYY')).toHaveLength(2)
    expect(within(dialog).queryByText('Vui lòng chọn ngày bắt đầu hiệu lực')).not.toBeInTheDocument()
    expect(svc.create).not.toHaveBeenCalled()
  })

  it('sửa thì điền sẵn dữ liệu và gọi update theo id', async () => {
    svc.update.mockImplementation(() => ok(CATEGORIES[0], 'Cập nhật mức thuế thành công'))
    renderPage()
    const row = await rowOf('VAT 8%')
    await userEvent.click(within(row).getByRole('button', { name: 'Sửa mức thuế' }))
    const dialog = await screen.findByRole('dialog', { name: 'Cập nhật mức thuế' })
    expect(field(dialog, /^Tên mức thuế/)).toHaveValue('VAT 8%')
    expect(field(dialog, /^Thuế suất/)).toHaveValue('8')
    expect(field(dialog, /^Bắt đầu hiệu lực/)).toHaveValue('01/01/2020')
    expect(field(dialog, /^Kết thúc hiệu lực/)).toHaveValue('')
    expect(field(dialog, /^Mô tả/)).toHaveValue('Giảm thuế theo nghị quyết')
    // Khi sửa không có chọn nhanh thuế suất
    expect(within(dialog).queryByRole('button', { name: '10%' })).not.toBeInTheDocument()

    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu thay đổi' }))
    await waitFor(() =>
      expect(svc.update).toHaveBeenCalledWith(1, {
        name: 'VAT 8%',
        rate: 8,
        effectiveFrom: '2020-01-01',
        effectiveTo: null,
        description: 'Giảm thuế theo nghị quyết'
      })
    )
  })

  it('sửa mức thuế đã có ngày kết thúc: không xóa được giới hạn', async () => {
    svc.update.mockImplementation(() => ok(CATEGORIES[1], 'Cập nhật mức thuế thành công'))
    renderPage()
    const row = await rowOf('VAT 10% mới')
    await userEvent.click(within(row).getByRole('button', { name: 'Sửa mức thuế' }))
    const dialog = await screen.findByRole('dialog', { name: 'Cập nhật mức thuế' })
    const to = field(dialog, /^Kết thúc hiệu lực/)
    expect(to).toHaveValue('31/12/2099')
    expect(within(dialog).getByText('Có thể đổi ngày, không thể xóa giới hạn đã có.')).toBeInTheDocument()

    await userEvent.clear(to)
    await userEvent.tab()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu thay đổi' }))
    // Câu gợi ý trở thành câu lỗi (role alert) và không gửi
    expect(await within(dialog).findByRole('alert')).toHaveTextContent('Có thể đổi ngày, không thể xóa giới hạn đã có.')
    expect(svc.update).not.toHaveBeenCalled()

    await userEvent.type(to, '30/06/2099')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu thay đổi' }))
    await waitFor(() =>
      expect(svc.update).toHaveBeenCalledWith(2, {
        name: 'VAT 10% mới',
        rate: 10,
        effectiveFrom: '2099-01-01',
        effectiveTo: '2099-06-30',
        description: ''
      })
    )
  })

  it('lưu lỗi thì giữ form mở và báo lỗi', async () => {
    svc.update.mockImplementation(() => apiError('Khoảng hiệu lực bị chồng lấn'))
    renderPage()
    const row = await rowOf('VAT 8%')
    await userEvent.click(within(row).getByRole('button', { name: 'Sửa mức thuế' }))
    const dialog = await screen.findByRole('dialog', { name: 'Cập nhật mức thuế' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu thay đổi' }))
    expect(await screen.findByText('Khoảng hiệu lực bị chồng lấn')).toBeInTheDocument()
    expect(screen.getByRole('dialog', { name: 'Cập nhật mức thuế' })).toBeInTheDocument()
  })
})

describe('xóa mức thuế', () => {
  it('hỏi qua useConfirm; Hủy thì không gọi service, Xóa thì gọi và tải lại', async () => {
    svc.remove.mockImplementation(() => ok(null, 'Đã xóa mức thuế'))
    renderPage()
    const row = await rowOf('VAT 8%')

    await userEvent.click(within(row).getByRole('button', { name: 'Xóa mức thuế' }))
    let confirm = await screen.findByRole('dialog', { name: 'Xóa mức thuế "VAT 8%"?' })
    expect(
      within(confirm).getByText(
        'Nếu mức thuế đã được dùng cho sản phẩm hoặc hóa đơn, hệ thống sẽ chuyển sang ngừng hiệu lực từ hôm nay thay vì xóa cứng.'
      )
    ).toBeInTheDocument()
    await userEvent.click(within(confirm).getByRole('button', { name: 'Hủy' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(svc.remove).not.toHaveBeenCalled()

    const callsBefore = svc.getList.mock.calls.length
    await userEvent.click(within(row).getByRole('button', { name: 'Xóa mức thuế' }))
    confirm = await screen.findByRole('dialog', { name: 'Xóa mức thuế "VAT 8%"?' })
    await userEvent.click(within(confirm).getByRole('button', { name: 'Xóa' }))
    await waitFor(() => expect(svc.remove).toHaveBeenCalledWith(1))
    expect(await screen.findByText('Đã xóa mức thuế')).toBeInTheDocument()
    await waitFor(() => expect(svc.getList.mock.calls.length).toBeGreaterThan(callsBefore))
  })
})

describe('gán thuế cho sản phẩm', () => {
  it('chọn sản phẩm, giữ lựa chọn khi tìm và gửi đúng danh sách id', async () => {
    svc.setTaxForProducts.mockImplementation(() => ok(null, 'Đã gán mức thuế cho 2 sản phẩm'))
    renderPage()
    const row = await rowOf('VAT 8%')
    await userEvent.click(within(row).getByRole('button', { name: 'Gán mức thuế cho sản phẩm' }))
    const dialog = await screen.findByRole('dialog', { name: 'Gán thuế cho sản phẩm' })
    expect(within(dialog).getByText('VAT 8%')).toBeInTheDocument()

    const submit = within(dialog).getByRole('button', { name: 'Gán cho sản phẩm' })
    expect(submit).toBeDisabled()

    const milk = (await within(dialog).findByText('Sữa tươi')).closest('tr') as HTMLElement
    expect(within(milk).getByText('VAT 10%')).toBeInTheDocument()
    expect(
      within(within(dialog).getByText('Bánh quy').closest('tr') as HTMLElement).getByText('Chưa gán thuế')
    ).toBeInTheDocument()
    expect(svc.getProducts).toHaveBeenLastCalledWith(0, 100, undefined)
    await userEvent.click(within(milk).getByRole('checkbox'))

    // Tìm kiếm phía server, lựa chọn trước vẫn giữ
    svc.getProducts.mockImplementation(() => ok({ content: [PRODUCTS[1]], totalElements: 1, totalPages: 1 }))
    await userEvent.type(within(dialog).getByPlaceholderText('Tìm theo tên sản phẩm...'), 'bánh')
    await waitFor(() => expect(svc.getProducts).toHaveBeenLastCalledWith(0, 100, 'bánh'))
    await waitFor(() => expect(within(dialog).queryByText('Nước suối')).not.toBeInTheDocument())
    const biscuit = within(dialog).getByText('Bánh quy').closest('tr') as HTMLElement
    await userEvent.click(within(biscuit).getByRole('checkbox'))

    const assign = within(dialog).getByRole('button', { name: 'Gán cho 2 sản phẩm' })
    await userEvent.click(assign)
    await waitFor(() => expect(svc.setTaxForProducts).toHaveBeenCalledWith(1, { productIds: [11, 12] }))
    expect(await screen.findByText('Đã gán mức thuế cho 2 sản phẩm')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Gán thuế cho sản phẩm' })).not.toBeInTheDocument())
  })

  it('lỗi tải sản phẩm thì báo lỗi và khóa nút gán', async () => {
    svc.getProducts.mockImplementation(() => apiError('Không kết nối được kho sản phẩm'))
    renderPage()
    const row = await rowOf('VAT 8%')
    await userEvent.click(within(row).getByRole('button', { name: 'Gán mức thuế cho sản phẩm' }))
    const dialog = await screen.findByRole('dialog', { name: 'Gán thuế cho sản phẩm' })
    expect(await within(dialog).findByText('Không tải được danh sách sản phẩm')).toBeInTheDocument()
    expect(within(dialog).getByText('Không kết nối được kho sản phẩm')).toBeInTheDocument()
    expect(within(dialog).getByRole('button', { name: 'Gán cho sản phẩm' })).toBeDisabled()
  })
})
