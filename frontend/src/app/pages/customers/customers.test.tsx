// Test trang Khách hàng: mock service và quyền, bọc ToastProvider + ConfirmProvider giống Root.tsx
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import type { RoleCode } from '@/shared/types/auth.type'
import type { Customer, CustomerInvoiceSummary } from '@/shared/types/customer.type'
import type { InvoiceDetail } from '@/shared/types/invoice.type'
import CustomersPage from './index'

const svc = vi.hoisted(() => ({
  getList: vi.fn(),
  create: vi.fn(),
  update: vi.fn(),
  remove: vi.fn(),
  getInvoices: vi.fn(),
  getPos: vi.fn(),
  getGroupPolicies: vi.fn(),
  getDetail: vi.fn()
}))
const auth = vi.hoisted(() => ({ roles: ['OWNER'] as RoleCode[] }))

vi.mock('@/shared/services/customer.service', () => ({
  default: {
    getList: svc.getList,
    create: svc.create,
    update: svc.update,
    remove: svc.remove,
    getInvoices: svc.getInvoices,
    getPos: svc.getPos,
    getGroupPolicies: svc.getGroupPolicies
  }
}))
vi.mock('@/shared/services/invoice.service', () => ({ default: { getDetail: svc.getDetail } }))
vi.mock('@/shared/hook/useAuthenHook', () => ({ default: () => ({ user: { roles: auth.roles } }) }))

const CUSTOMERS: Customer[] = [
  {
    id: 1,
    code: 'KH-00001',
    name: 'Nguyễn Văn An',
    phone: '0900000001',
    email: 'an@example.com',
    address: 'Hà Nội',
    customerGroup: 'VIP',
    customerGroupPolicyId: 3,
    point: 1200
  },
  {
    id: 2,
    code: 'KH-00002',
    name: 'Trần Thị Bình',
    phone: null,
    email: null,
    address: null,
    customerGroup: 'RETAIL',
    customerGroupPolicyId: 1,
    point: 0
  }
]

const invoiceRow = (n: number): CustomerInvoiceSummary => ({
  invoiceId: n,
  code: `HD-2026-${String(n).padStart(4, '0')}`,
  createdAt: '2026-10-30T09:15:00',
  type: 'SALE',
  paymentMethod: 'CASH',
  subtotal: 200000,
  discountAmount: 0,
  taxAmount: 20000,
  totalAmount: 220000,
  status: 'COMPLETED',
  itemCount: 2
})

const DETAIL: InvoiceDetail = {
  id: 1,
  code: 'HD-2026-0001',
  type: 'SALE',
  customerName: 'Nguyễn Văn An',
  customerPhone: '0900000001',
  warehouseName: 'Kho chính',
  subtotal: 200000,
  discountAmount: 10000,
  taxAmount: 19000,
  totalAmount: 209000,
  paymentMethod: 'CASH',
  status: 'COMPLETED',
  createdAt: '2026-10-30T09:15:00',
  createdByName: 'Thu ngân 1',
  items: [
    {
      variantId: 11,
      sku: 'SKU-SUA-01',
      variantName: 'Sữa tươi 1L',
      quantity: 2,
      unitPrice: 100000,
      discountRate: 5,
      discountAmount: 10000,
      taxRate: 10,
      taxAmount: 19000,
      lineTotal: 209000
    }
  ],
  stockWarnings: []
}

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
        <CustomersPage />
      </ConfirmProvider>
    </ToastProvider>
  )

const rowOf = async (text: string) => (await screen.findByText(text)).closest('tr') as HTMLElement

beforeEach(() => {
  vi.clearAllMocks()
  auth.roles = ['OWNER']
  svc.getList.mockImplementation(() => ok({ content: CUSTOMERS, totalElements: 25, totalPages: 3 }))
  svc.getGroupPolicies.mockImplementation(() =>
    ok([
      { id: 1, customerGroup: 'RETAIL', defaultDiscountRate: 0, maxDiscountRate: 5 },
      { id: 2, customerGroup: 'WHOLESALE', defaultDiscountRate: 3, maxDiscountRate: 10 },
      { id: 3, customerGroup: 'VIP', defaultDiscountRate: 5, maxDiscountRate: null }
    ])
  )
})

describe('danh sách và quyền', () => {
  it('hiện dữ liệu và đủ nút ghi khi có quyền', async () => {
    renderPage()
    const row = await rowOf('Nguyễn Văn An')
    expect(within(row).getByText('KH-00001')).toBeInTheDocument()
    expect(within(row).getByText('0900000001')).toBeInTheDocument()
    expect(within(row).getByText('VIP')).toBeInTheDocument()
    expect(within(row).getByRole('button', { name: 'Lịch sử hóa đơn' })).toBeInTheDocument()
    expect(within(row).getByRole('button', { name: 'Sửa khách hàng' })).toBeInTheDocument()
    expect(within(row).getByRole('button', { name: 'Xóa khách hàng' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Thêm khách hàng' })).toBeInTheDocument()
    expect(svc.getList).toHaveBeenCalledWith(0, 10, undefined, undefined)
  })

  it('người chỉ đọc không thấy nút thêm, sửa, xóa', async () => {
    auth.roles = ['ACCOUNTANT']
    renderPage()
    const row = await rowOf('Nguyễn Văn An')
    expect(within(row).getByRole('button', { name: 'Lịch sử hóa đơn' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Thêm khách hàng' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Sửa khách hàng' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Xóa khách hàng' })).not.toBeInTheDocument()
    // Tra cứu POS là thao tác đọc nên vẫn còn
    expect(screen.getByRole('button', { name: 'Tra cứu POS' })).toBeInTheDocument()
  })

  it('bảng trống: chỉ người có quyền mới thấy nút thêm khách đầu tiên', async () => {
    svc.getList.mockImplementation(() => ok({ content: [], totalElements: 0, totalPages: 0 }))
    auth.roles = ['ACCOUNTANT']
    const { unmount } = renderPage()
    expect(await screen.findByText('Chưa có khách hàng nào phù hợp')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Thêm khách hàng đầu tiên' })).not.toBeInTheDocument()
    unmount()
    auth.roles = ['SALES_STAFF']
    renderPage()
    expect(await screen.findByRole('button', { name: 'Thêm khách hàng đầu tiên' })).toBeInTheDocument()
  })

  it('phân trang và đổi số dòng gọi lại API đúng tham số', async () => {
    renderPage()
    await rowOf('Nguyễn Văn An')
    await userEvent.click(screen.getByRole('button', { name: '2' }))
    await waitFor(() => expect(svc.getList).toHaveBeenLastCalledWith(1, 10, undefined, undefined))
    await userEvent.selectOptions(screen.getByLabelText('Số dòng mỗi trang'), '20')
    await waitFor(() => expect(svc.getList).toHaveBeenLastCalledWith(0, 20, undefined, undefined))
  })

  it('lọc theo nhóm rồi xóa lọc', async () => {
    renderPage()
    await rowOf('Nguyễn Văn An')
    await userEvent.selectOptions(screen.getByLabelText('Nhóm khách'), 'VIP')
    await waitFor(() => expect(svc.getList).toHaveBeenLastCalledWith(0, 10, undefined, 'VIP'))
    await userEvent.click(screen.getByRole('button', { name: 'Xóa lọc' }))
    await waitFor(() => expect(svc.getList).toHaveBeenLastCalledWith(0, 10, undefined, undefined))
  })

  it('lỗi tải danh sách hiện thông báo và nút Thử lại', async () => {
    svc.getList.mockImplementationOnce(() => apiError('Mất kết nối máy chủ'))
    renderPage()
    expect(await screen.findByText('Không tải được danh sách khách hàng')).toBeInTheDocument()
    expect(screen.getByText('Mất kết nối máy chủ')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Thử lại' }))
    expect(await rowOf('Nguyễn Văn An')).toBeInTheDocument()
  })
})

describe('form khách hàng', () => {
  it('giữ luật kiểm tra cũ và gửi payload khi tạo', async () => {
    svc.create.mockImplementation(() => ok(CUSTOMERS[0], 'Tạo khách hàng thành công'))
    renderPage()
    await rowOf('Nguyễn Văn An')
    await userEvent.click(screen.getByRole('button', { name: 'Thêm khách hàng' }))
    const dialog = await screen.findByRole('dialog', { name: 'Thêm khách hàng mới' })

    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo khách hàng' }))
    expect(await within(dialog).findByText('Vui lòng nhập tên khách hàng')).toBeInTheDocument()

    await userEvent.type(within(dialog).getByLabelText(/^Tên khách hàng/), '   ')
    await userEvent.type(within(dialog).getByLabelText(/^Số điện thoại/), '12345')
    await userEvent.type(within(dialog).getByLabelText(/^Email/), 'sai-dinh-dang')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo khách hàng' }))
    expect(await within(dialog).findByText('Số điện thoại phải gồm 10 số và bắt đầu bằng 0')).toBeInTheDocument()
    expect(within(dialog).getByText('Email không đúng định dạng')).toBeInTheDocument()
    expect(within(dialog).getByText('Vui lòng nhập tên khách hàng')).toBeInTheDocument()
    expect(svc.create).not.toHaveBeenCalled()

    const name = within(dialog).getByLabelText(/^Tên khách hàng/)
    await userEvent.clear(name)
    await userEvent.type(name, '  Lê Văn Cường ')
    const phone = within(dialog).getByLabelText(/^Số điện thoại/)
    await userEvent.clear(phone)
    await userEvent.type(phone, '0912345678')
    await userEvent.clear(within(dialog).getByLabelText(/^Email/))
    await userEvent.selectOptions(within(dialog).getByLabelText(/^Nhóm khách hàng/), 'WHOLESALE')
    expect(within(dialog).getByText('Chiết khấu mặc định 3%; tối đa 10%.')).toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo khách hàng' }))

    await waitFor(() =>
      expect(svc.create).toHaveBeenCalledWith({
        name: 'Lê Văn Cường',
        phone: '0912345678',
        email: undefined,
        address: undefined,
        customerGroup: 'WHOLESALE',
        note: undefined
      })
    )
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Thêm khách hàng mới' })).not.toBeInTheDocument())
    expect(await screen.findByText('Tạo khách hàng thành công')).toBeInTheDocument()
  })

  it('sửa thì điền sẵn dữ liệu và gọi update theo id', async () => {
    svc.update.mockImplementation(() => ok(CUSTOMERS[0], 'Cập nhật thành công'))
    renderPage()
    const row = await rowOf('Nguyễn Văn An')
    await userEvent.click(within(row).getByRole('button', { name: 'Sửa khách hàng' }))
    const dialog = await screen.findByRole('dialog', { name: 'Cập nhật khách hàng' })
    expect(within(dialog).getByLabelText(/^Tên khách hàng/)).toHaveValue('Nguyễn Văn An')
    expect(within(dialog).getByLabelText(/^Số điện thoại/)).toHaveValue('0900000001')
    expect(within(dialog).getByLabelText(/^Email/)).toHaveValue('an@example.com')
    expect(within(dialog).getByLabelText(/^Địa chỉ/)).toHaveValue('Hà Nội')
    await waitFor(() => expect(within(dialog).getByLabelText(/^Nhóm khách hàng/)).toHaveValue('VIP'))
    expect(
      within(dialog).getByText('Để trống để giữ nguyên ghi chú cũ. Ghi chú hiện không được trả về khi sửa.')
    ).toBeInTheDocument()

    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu thay đổi' }))
    await waitFor(() =>
      expect(svc.update).toHaveBeenCalledWith(1, {
        name: 'Nguyễn Văn An',
        phone: '0900000001',
        email: 'an@example.com',
        address: 'Hà Nội',
        customerGroup: 'VIP',
        note: undefined
      })
    )
  })

  it('lưu lỗi thì giữ form mở', async () => {
    svc.update.mockImplementation(() => apiError('Số điện thoại đã tồn tại'))
    renderPage()
    const row = await rowOf('Nguyễn Văn An')
    await userEvent.click(within(row).getByRole('button', { name: 'Sửa khách hàng' }))
    const dialog = await screen.findByRole('dialog', { name: 'Cập nhật khách hàng' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu thay đổi' }))
    expect(await screen.findByText('Số điện thoại đã tồn tại')).toBeInTheDocument()
    expect(screen.getByRole('dialog', { name: 'Cập nhật khách hàng' })).toBeInTheDocument()
  })
})

describe('xóa khách hàng', () => {
  it('hỏi qua useConfirm; Hủy thì không gọi service, Xóa thì gọi và tải lại', async () => {
    svc.remove.mockImplementation(() => ok(null, 'Đã xóa khách hàng'))
    renderPage()
    const row = await rowOf('Nguyễn Văn An')

    await userEvent.click(within(row).getByRole('button', { name: 'Xóa khách hàng' }))
    let confirm = await screen.findByRole('dialog', { name: 'Xóa khách hàng "Nguyễn Văn An"?' })
    expect(
      within(confirm).getByText(
        'Khách hàng sẽ bị xóa mềm và không còn hiển thị trong danh sách. Lịch sử hóa đơn vẫn được giữ lại.'
      )
    ).toBeInTheDocument()
    await userEvent.click(within(confirm).getByRole('button', { name: 'Hủy' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(svc.remove).not.toHaveBeenCalled()

    const callsBefore = svc.getList.mock.calls.length
    await userEvent.click(within(row).getByRole('button', { name: 'Xóa khách hàng' }))
    confirm = await screen.findByRole('dialog', { name: 'Xóa khách hàng "Nguyễn Văn An"?' })
    await userEvent.click(within(confirm).getByRole('button', { name: 'Xóa' }))
    await waitFor(() => expect(svc.remove).toHaveBeenCalledWith(1))
    expect(await screen.findByText('Đã xóa khách hàng')).toBeInTheDocument()
    await waitFor(() => expect(svc.getList.mock.calls.length).toBeGreaterThan(callsBefore))
  })
})

describe('lịch sử mua và chi tiết hóa đơn', () => {
  beforeEach(() => {
    svc.getInvoices.mockImplementation((_id: number, page: number) =>
      ok({
        customerId: 1,
        customerName: 'Nguyễn Văn An',
        phone: '0900000001',
        email: 'an@example.com',
        totalElements: 12,
        totalPages: 2,
        invoices: page === 0 ? [invoiceRow(1), invoiceRow(2)] : [invoiceRow(11)]
      })
    )
    svc.getDetail.mockImplementation(() => ok(DETAIL))
  })

  it('hiện hóa đơn, phân trang, mở chi tiết; Esc chỉ đóng hộp chi tiết', async () => {
    renderPage()
    const row = await rowOf('Nguyễn Văn An')
    await userEvent.click(within(row).getByRole('button', { name: 'Lịch sử hóa đơn' }))
    const history = await screen.findByRole('dialog', { name: 'Lịch sử hóa đơn' })
    expect(await within(history).findByText('HD-2026-0001')).toBeInTheDocument()
    expect(within(history).getByText('HD-2026-0002')).toBeInTheDocument()
    expect(svc.getInvoices).toHaveBeenLastCalledWith(1, 0, 10)

    await userEvent.click(within(history).getByRole('button', { name: '2' }))
    expect(await within(history).findByText('HD-2026-0011')).toBeInTheDocument()
    expect(svc.getInvoices).toHaveBeenLastCalledWith(1, 1, 10)

    const invoice = within(history).getByText('HD-2026-0011').closest('tr') as HTMLElement
    await userEvent.click(within(invoice).getByRole('button', { name: 'Xem chi tiết hóa đơn' }))
    const detail = await screen.findByRole('dialog', { name: 'Chi tiết hóa đơn' })
    expect(svc.getDetail).toHaveBeenCalledWith(11)
    expect(await within(detail).findByText('SKU-SUA-01')).toBeInTheDocument()
    // Hàng tổng cuối bảng bằng tổng tiền hóa đơn
    const summary = detail.querySelector('tfoot') as HTMLElement
    expect(summary).not.toBeNull()
    expect(within(summary).getByText('Tổng cộng')).toBeInTheDocument()
    expect(summary.textContent?.replace(/\s/g, '')).toContain('209.000đ')

    await userEvent.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Chi tiết hóa đơn' })).not.toBeInTheDocument())
    expect(screen.getByRole('dialog', { name: 'Lịch sử hóa đơn' })).toBeInTheDocument()

    await userEvent.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Lịch sử hóa đơn' })).not.toBeInTheDocument())
  })

  it('khách chưa có hóa đơn thì hiện trạng thái trống', async () => {
    svc.getInvoices.mockImplementation(() =>
      ok({
        customerId: 2,
        customerName: 'Trần Thị Bình',
        phone: null,
        email: null,
        totalElements: 0,
        totalPages: 0,
        invoices: []
      })
    )
    renderPage()
    const row = await rowOf('Trần Thị Bình')
    await userEvent.click(within(row).getByRole('button', { name: 'Lịch sử hóa đơn' }))
    const history = await screen.findByRole('dialog', { name: 'Lịch sử hóa đơn' })
    expect(await within(history).findByText('Khách hàng chưa có hóa đơn nào')).toBeInTheDocument()
  })
})

describe('tra cứu POS', () => {
  it('nhập số điện thoại rồi Enter thì gọi service và hiện kết quả', async () => {
    svc.getPos.mockImplementation(() =>
      ok({
        id: 1,
        code: 'KH-00001',
        name: 'Nguyễn Văn An',
        phone: '0900000014',
        customerGroup: 'VIP',
        point: 1200,
        defaultDiscountRate: 5,
        maxDiscountRate: 15
      })
    )
    renderPage()
    await rowOf('Nguyễn Văn An')
    await userEvent.click(screen.getByRole('button', { name: 'Tra cứu POS' }))
    const dialog = await screen.findByRole('dialog', { name: 'Tra cứu khách hàng tại quầy' })
    const input = within(dialog).getByPlaceholderText('Nhập số điện thoại, ví dụ 0900000014')
    // Focus đặt ở khung hình kế tiếp (useDialogFocus), máy chạy nặng thì đến chậm
    await waitFor(() => expect(input).toHaveFocus())

    await userEvent.keyboard('{Enter}')
    expect(await within(dialog).findByText('Vui lòng nhập số điện thoại cần tra cứu')).toBeInTheDocument()
    expect(svc.getPos).not.toHaveBeenCalled()

    await userEvent.type(input, ' 0900000014 {Enter}')
    await waitFor(() => expect(svc.getPos).toHaveBeenCalledWith('0900000014'))
    expect(await within(dialog).findByText('0900000014')).toBeInTheDocument()
    expect(within(dialog).getByText('15%')).toBeInTheDocument()
  })

  it('không tìm thấy thì báo lỗi từ service', async () => {
    svc.getPos.mockImplementation(() => apiError('Không có khách hàng với số điện thoại này'))
    renderPage()
    await rowOf('Nguyễn Văn An')
    await userEvent.click(screen.getByRole('button', { name: 'Tra cứu POS' }))
    const dialog = await screen.findByRole('dialog', { name: 'Tra cứu khách hàng tại quầy' })
    await userEvent.type(within(dialog).getByPlaceholderText('Nhập số điện thoại, ví dụ 0900000014'), '0911111111')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tra cứu' }))
    expect(await within(dialog).findByText('Không tìm thấy khách hàng')).toBeInTheDocument()
    expect(within(dialog).getByText('Không có khách hàng với số điện thoại này')).toBeInTheDocument()
  })
})
