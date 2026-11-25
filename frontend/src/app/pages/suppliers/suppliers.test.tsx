// Test trang Nhà cung cấp: mock service và quyền, bọc ToastProvider + ConfirmProvider giống Root.tsx
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import type { RoleCode } from '@/shared/types/auth.type'
import type {
  Supplier,
  SupplierDebtDetail,
  SupplierDebtSummary,
  SupplierPayment,
  SupplierPaymentDetail,
  SupplierPurchaseOrderSummary
} from '@/shared/types/supplier.type'
import SuppliersPage from './index'

const svc = vi.hoisted(() => ({
  getList: vi.fn(),
  create: vi.fn(),
  update: vi.fn(),
  lock: vi.fn(),
  unlock: vi.fn(),
  getPurchaseOrders: vi.fn(),
  getPayments: vi.fn(),
  getPaymentDetail: vi.fn(),
  getDebts: vi.fn(),
  getDebtDetail: vi.fn(),
  createPayment: vi.fn(),
  payOpeningBalance: vi.fn()
}))
const auth = vi.hoisted(() => ({ roles: ['OWNER'] as RoleCode[] }))

vi.mock('@/shared/services/supplier.service', () => ({ default: svc }))
vi.mock('@/shared/hook/useAuthenHook', () => ({ default: () => ({ user: { roles: auth.roles } }) }))
// Hộp chi tiết phiếu nhập thuộc trang Phiếu nhập (agent khác đang chuyển): chỉ kiểm tra được mở đúng phiếu
vi.mock('../purchase-orders/components/purchase-order-detail-modal', () => ({
  default: ({ open, orderId, orderCode }: { open: boolean; orderId: number | null; orderCode?: string }) =>
    open ? <div data-testid='po-detail'>{`${orderId} ${orderCode}`}</div> : null
}))

const SUPPLIERS: Supplier[] = [
  {
    id: 1,
    code: 'NCC-00001',
    name: 'Công ty An Phát',
    taxCode: '0101234567',
    phone: '0900000001',
    email: 'anphat@example.com',
    address: 'Hà Nội',
    contactPerson: 'Trần Thị Bình',
    paymentTerm: 'NET_30',
    openingBalance: 2000000,
    status: 'ACTIVE',
    debt: 3000000
  },
  {
    id: 2,
    code: 'NCC-00002',
    name: 'Cửa hàng Bình Minh',
    taxCode: '0109876543',
    phone: '0900000002',
    email: 'binhminh@example.com',
    address: 'Hải Phòng',
    contactPerson: 'Lê Văn Cường',
    paymentTerm: 'COD',
    openingBalance: 0,
    status: 'INACTIVE',
    debt: 0
  }
]

const DEBTS: SupplierDebtSummary[] = [
  {
    id: 1,
    code: 'NCC-00001',
    name: 'Công ty An Phát',
    totalDebt: 3000000,
    overdueDebt: 300000,
    openingBalance: 2000000,
    orderDebt: 1000000
  }
]

const DEBT_DETAIL: SupplierDebtDetail = {
  openingBalance: 2000000,
  totalDebt: 3000000,
  items: [
    {
      id: 11,
      code: 'PN-001',
      date: '2026-09-01',
      dueDate: '2026-10-01',
      totalAmount: 500000,
      paidAmount: 200000,
      remainingAmount: 300000
    },
    {
      id: 12,
      code: 'PN-002',
      date: '2026-10-01',
      dueDate: null,
      totalAmount: 700000,
      paidAmount: 0,
      remainingAmount: 700000
    }
  ]
}

const PURCHASE_ORDERS: SupplierPurchaseOrderSummary[] = [
  {
    id: 11,
    code: 'PN-001',
    date: '2026-09-01',
    status: 'COMPLETED',
    subtotal: 450000,
    taxAmount: 50000,
    totalAmount: 500000,
    paidAmount: 200000,
    paymentStatus: 'PARTIAL'
  },
  {
    id: 14,
    code: 'PN-004',
    date: '2026-07-01',
    status: 'CANCELLED',
    subtotal: 100000,
    taxAmount: 0,
    totalAmount: 100000,
    paidAmount: 0,
    paymentStatus: 'UNPAID'
  }
]

const PAYMENTS: SupplierPayment[] = [
  {
    id: 31,
    code: 'PC-0031',
    amount: 200000,
    paymentMethod: 'TRANSFER',
    paymentDate: '2026-09-15',
    note: 'Trả đợt 1',
    kind: 'ORDER'
  },
  {
    id: 32,
    code: 'PC-0032',
    amount: 500000,
    paymentMethod: 'CASH',
    paymentDate: '2026-09-20',
    note: null,
    kind: 'OPENING'
  }
]

const PAYMENT_DETAIL: SupplierPaymentDetail = {
  id: 31,
  code: 'PC-0031',
  supplierId: 1,
  supplierCode: 'NCC-00001',
  supplierName: 'Công ty An Phát',
  amount: 200000,
  paymentMethod: 'TRANSFER',
  paymentDate: '2026-09-15',
  kind: 'ORDER',
  note: 'Trả đợt 1',
  createdBy: 'Kế toán 1',
  createdAt: '2026-09-15T10:30:00',
  allocations: [
    {
      purchaseOrderId: 11,
      purchaseOrderCode: 'PN-001',
      purchaseOrderDate: '2026-09-01',
      purchaseOrderTotalAmount: 500000,
      amount: 150000
    },
    {
      purchaseOrderId: 12,
      purchaseOrderCode: 'PN-002',
      purchaseOrderDate: '2026-10-01',
      purchaseOrderTotalAmount: 700000,
      amount: 50000
    }
  ]
}

const ok = <T,>(data: T, message = 'OK') => Promise.resolve({ data: { code: 200, message, data } })
const page = <T,>(content: T[], totalElements = content.length) =>
  ok({ content, totalElements, totalPages: Math.max(1, Math.ceil(totalElements / 10)) })
const apiError = (message: string) =>
  Promise.reject(
    Object.assign(new Error(message), { isAxiosError: true, response: { status: 400, data: { message } } })
  )

const renderPage = () =>
  render(
    <ToastProvider>
      <ConfirmProvider>
        <SuppliersPage />
      </ConfirmProvider>
    </ToastProvider>
  )

const rowOf = async (text: string, container: HTMLElement | Document = document) =>
  (await within(container as HTMLElement).findByText(text)).closest('tr') as HTMLElement

beforeEach(() => {
  vi.clearAllMocks()
  auth.roles = ['OWNER']
  svc.getList.mockImplementation(() => page(SUPPLIERS, 25))
  svc.getDebts.mockImplementation(() => page(DEBTS))
  svc.getDebtDetail.mockImplementation(() => ok(DEBT_DETAIL))
  svc.getPurchaseOrders.mockImplementation(() => page(PURCHASE_ORDERS))
  svc.getPayments.mockImplementation(() => page(PAYMENTS))
  svc.getPaymentDetail.mockImplementation(() => ok(PAYMENT_DETAIL))
})

describe('danh sách và quyền', () => {
  it('hiện dữ liệu, trạng thái và đủ nút ghi khi có quyền', async () => {
    renderPage()
    const row = await rowOf('Công ty An Phát')
    expect(within(row).getByText('NCC-00001')).toBeInTheDocument()
    expect(within(row).getByText('MST: 0101234567')).toBeInTheDocument()
    expect(within(row).getByText('NET 30')).toBeInTheDocument()
    expect(within(row).getByText('Đang hợp tác')).toBeInTheDocument()
    expect(within(row).getByRole('button', { name: 'Lịch sử nhà cung cấp' })).toBeInTheDocument()
    expect(within(row).getByRole('button', { name: 'Sửa nhà cung cấp' })).toBeInTheDocument()
    expect(within(row).getByRole('button', { name: 'Khóa nhà cung cấp' })).toBeInTheDocument()
    const locked = await rowOf('Cửa hàng Bình Minh')
    expect(within(locked).getByText('Đã khóa')).toBeInTheDocument()
    expect(within(locked).getByRole('button', { name: 'Mở khóa nhà cung cấp' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Thêm nhà cung cấp' })).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'Công nợ phải trả' })).toBeInTheDocument()
    expect(svc.getList).toHaveBeenCalledWith(0, 10, undefined, undefined)
  })

  it('kế toán chỉ xem: không có nút ghi nhưng có tab công nợ', async () => {
    auth.roles = ['ACCOUNTANT']
    renderPage()
    const row = await rowOf('Công ty An Phát')
    expect(within(row).getByRole('button', { name: 'Lịch sử nhà cung cấp' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Thêm nhà cung cấp' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Sửa nhà cung cấp' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Khóa nhà cung cấp' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Mở khóa nhà cung cấp' })).not.toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'Công nợ phải trả' })).toBeInTheDocument()
  })

  it('thủ kho có quyền ghi nhưng không thấy tab công nợ', async () => {
    auth.roles = ['WAREHOUSE_STAFF']
    renderPage()
    await rowOf('Công ty An Phát')
    expect(screen.getByRole('button', { name: 'Thêm nhà cung cấp' })).toBeInTheDocument()
    expect(screen.queryByRole('tab', { name: 'Công nợ phải trả' })).not.toBeInTheDocument()
  })

  it('bảng trống: chỉ người có quyền mới thấy nút thêm nhà cung cấp đầu tiên', async () => {
    svc.getList.mockImplementation(() => page([], 0))
    auth.roles = ['ACCOUNTANT']
    const { unmount } = renderPage()
    expect(await screen.findByText('Chưa có nhà cung cấp nào phù hợp')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Thêm nhà cung cấp đầu tiên' })).not.toBeInTheDocument()
    unmount()
    auth.roles = ['WAREHOUSE_STAFF']
    renderPage()
    expect(await screen.findByRole('button', { name: 'Thêm nhà cung cấp đầu tiên' })).toBeInTheDocument()
  })

  it('phân trang và đổi số dòng gọi lại API đúng tham số', async () => {
    renderPage()
    await rowOf('Công ty An Phát')
    await userEvent.click(screen.getByRole('button', { name: '2' }))
    await waitFor(() => expect(svc.getList).toHaveBeenLastCalledWith(1, 10, undefined, undefined))
    await userEvent.selectOptions(screen.getByLabelText('Số dòng mỗi trang'), '20')
    await waitFor(() => expect(svc.getList).toHaveBeenLastCalledWith(0, 20, undefined, undefined))
  })

  it('lọc theo trạng thái gọi API với trạng thái đã chọn', async () => {
    renderPage()
    await rowOf('Công ty An Phát')
    await userEvent.selectOptions(screen.getByLabelText('Trạng thái'), 'INACTIVE')
    await waitFor(() => expect(svc.getList).toHaveBeenLastCalledWith(0, 10, undefined, 'INACTIVE'))
    await userEvent.selectOptions(screen.getByLabelText('Trạng thái'), '')
    await waitFor(() => expect(svc.getList).toHaveBeenLastCalledWith(0, 10, undefined, undefined))
  })

  it('lỗi tải danh sách hiện thông báo và nút Thử lại', async () => {
    svc.getList.mockImplementationOnce(() => apiError('Mất kết nối máy chủ'))
    renderPage()
    expect(await screen.findByText('Không tải được danh sách nhà cung cấp')).toBeInTheDocument()
    expect(screen.getByText('Mất kết nối máy chủ')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Thử lại' }))
    expect(await rowOf('Công ty An Phát')).toBeInTheDocument()
  })
})

describe('khóa và mở khóa', () => {
  it('khóa hỏi qua useConfirm; Hủy thì không gọi, Khóa thì gọi và tải lại', async () => {
    svc.lock.mockImplementation(() => ok(null, 'Đã khóa nhà cung cấp'))
    renderPage()
    const row = await rowOf('Công ty An Phát')

    await userEvent.click(within(row).getByRole('button', { name: 'Khóa nhà cung cấp' }))
    let confirm = await screen.findByRole('dialog', { name: 'Khóa nhà cung cấp "Công ty An Phát"?' })
    expect(
      within(confirm).getByText(
        'Chỉ khóa được khi nhà cung cấp không còn công nợ. Sau khi khóa sẽ không thể tạo phiếu nhập mới.'
      )
    ).toBeInTheDocument()
    await userEvent.click(within(confirm).getByRole('button', { name: 'Hủy' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(svc.lock).not.toHaveBeenCalled()

    const callsBefore = svc.getList.mock.calls.length
    await userEvent.click(within(row).getByRole('button', { name: 'Khóa nhà cung cấp' }))
    confirm = await screen.findByRole('dialog', { name: 'Khóa nhà cung cấp "Công ty An Phát"?' })
    await userEvent.click(within(confirm).getByRole('button', { name: 'Khóa' }))
    await waitFor(() => expect(svc.lock).toHaveBeenCalledWith(1))
    expect(await screen.findByText('Đã khóa nhà cung cấp')).toBeInTheDocument()
    await waitFor(() => expect(svc.getList.mock.calls.length).toBeGreaterThan(callsBefore))
  })

  it('mở khóa hỏi lại rồi gọi service; lỗi thì báo lỗi', async () => {
    svc.unlock.mockImplementation(() => apiError('Không mở khóa được'))
    renderPage()
    const row = await rowOf('Cửa hàng Bình Minh')
    await userEvent.click(within(row).getByRole('button', { name: 'Mở khóa nhà cung cấp' }))
    const confirm = await screen.findByRole('dialog', { name: 'Mở khóa nhà cung cấp "Cửa hàng Bình Minh"?' })
    expect(within(confirm).getByText('Nhà cung cấp sẽ có thể phát sinh phiếu nhập mới trở lại.')).toBeInTheDocument()
    await userEvent.click(within(confirm).getByRole('button', { name: 'Mở khóa' }))
    await waitFor(() => expect(svc.unlock).toHaveBeenCalledWith(2))
    expect(await screen.findByText('Không mở khóa được')).toBeInTheDocument()
  })
})

describe('form nhà cung cấp', () => {
  const fill = async (dialog: HTMLElement, label: RegExp, text: string) => {
    const input = within(dialog).getByLabelText(label)
    await userEvent.clear(input)
    await userEvent.type(input, text)
  }

  it('giữ luật kiểm tra cũ và gửi payload khi tạo', async () => {
    svc.create.mockImplementation(() => ok(SUPPLIERS[0], 'Tạo nhà cung cấp thành công'))
    renderPage()
    await rowOf('Công ty An Phát')
    await userEvent.click(screen.getByRole('button', { name: 'Thêm nhà cung cấp' }))
    const dialog = await screen.findByRole('dialog', { name: 'Thêm nhà cung cấp mới' })

    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo nhà cung cấp' }))
    expect(await within(dialog).findByText('Vui lòng nhập tên nhà cung cấp')).toBeInTheDocument()
    expect(within(dialog).getByText('Vui lòng nhập mã số thuế')).toBeInTheDocument()
    expect(within(dialog).getByText('Vui lòng nhập số điện thoại')).toBeInTheDocument()
    expect(within(dialog).getByText('Vui lòng nhập email')).toBeInTheDocument()
    expect(within(dialog).getByText('Vui lòng nhập người liên hệ')).toBeInTheDocument()
    expect(within(dialog).getByText('Vui lòng nhập địa chỉ')).toBeInTheDocument()

    await fill(dialog, /^Mã số thuế/, '12345')
    await fill(dialog, /^Số điện thoại/, '12345')
    await fill(dialog, /^Email/, 'sai-dinh-dang')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo nhà cung cấp' }))
    expect(await within(dialog).findByText('Mã số thuế phải là 10 hoặc 13 chữ số')).toBeInTheDocument()
    expect(within(dialog).getByText('Số điện thoại phải gồm 10 số và bắt đầu bằng 0')).toBeInTheDocument()
    expect(within(dialog).getByText('Email không đúng định dạng')).toBeInTheDocument()
    expect(svc.create).not.toHaveBeenCalled()

    await fill(dialog, /^Tên nhà cung cấp/, '  Công ty Mới ')
    await fill(dialog, /^Mã số thuế/, '0101111111')
    await fill(dialog, /^Số điện thoại/, '0911111111')
    await fill(dialog, /^Email/, ' moi@example.com ')
    await fill(dialog, /^Người liên hệ/, 'Phạm Dũng')
    await fill(dialog, /^Địa chỉ/, 'Đà Nẵng')
    await userEvent.selectOptions(within(dialog).getByLabelText(/^Điều khoản thanh toán/), 'NET_60')
    expect(within(dialog).getByLabelText(/^Dư nợ đầu kỳ/)).toHaveValue('0')
    await fill(dialog, /^Dư nợ đầu kỳ/, '1500000')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo nhà cung cấp' }))

    await waitFor(() =>
      expect(svc.create).toHaveBeenCalledWith({
        name: 'Công ty Mới',
        taxCode: '0101111111',
        phone: '0911111111',
        email: 'moi@example.com',
        address: 'Đà Nẵng',
        contactPerson: 'Phạm Dũng',
        paymentTerm: 'NET_60',
        openingBalance: 1500000
      })
    )
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Thêm nhà cung cấp mới' })).not.toBeInTheDocument())
    expect(await screen.findByText('Tạo nhà cung cấp thành công')).toBeInTheDocument()
  })

  it('dư nợ đầu kỳ gõ sai thì báo tại ô, khóa nút và không tạo', async () => {
    renderPage()
    await rowOf('Công ty An Phát')
    await userEvent.click(screen.getByRole('button', { name: 'Thêm nhà cung cấp' }))
    const dialog = await screen.findByRole('dialog', { name: 'Thêm nhà cung cấp mới' })
    await fill(dialog, /^Tên nhà cung cấp/, 'Công ty Mới')
    await fill(dialog, /^Mã số thuế/, '0101111111')
    await fill(dialog, /^Số điện thoại/, '0911111111')
    await fill(dialog, /^Email/, 'moi@example.com')
    await fill(dialog, /^Người liên hệ/, 'Phạm Dũng')
    await fill(dialog, /^Địa chỉ/, 'Đà Nẵng')
    await fill(dialog, /^Dư nợ đầu kỳ/, '1,5tr')
    await userEvent.tab()
    expect(await within(dialog).findByText('Giá trị không hợp lệ')).toBeInTheDocument()
    expect(within(dialog).getByRole('button', { name: 'Tạo nhà cung cấp' })).toBeDisabled()
    await userEvent.type(within(dialog).getByLabelText(/^Dư nợ đầu kỳ/), '{Enter}')
    expect(svc.create).not.toHaveBeenCalled()

    // Xóa trắng ô thì gỡ lỗi gõ sai, nhưng luật bắt buộc cũ báo lỗi thay vì ngầm lưu 0
    await userEvent.clear(within(dialog).getByLabelText(/^Dư nợ đầu kỳ/))
    await userEvent.tab()
    await waitFor(() => expect(within(dialog).getByRole('button', { name: 'Tạo nhà cung cấp' })).toBeEnabled())
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo nhà cung cấp' }))
    expect(await within(dialog).findByText('Vui lòng nhập dư nợ đầu kỳ')).toBeInTheDocument()
    expect(svc.create).not.toHaveBeenCalled()
  })

  it('sửa thì điền sẵn dữ liệu, không có ô dư nợ đầu kỳ và gọi update theo id', async () => {
    svc.update.mockImplementation(() => ok(SUPPLIERS[0], 'Cập nhật thành công'))
    renderPage()
    const row = await rowOf('Công ty An Phát')
    await userEvent.click(within(row).getByRole('button', { name: 'Sửa nhà cung cấp' }))
    const dialog = await screen.findByRole('dialog', { name: 'Cập nhật nhà cung cấp' })
    expect(within(dialog).getByLabelText(/^Tên nhà cung cấp/)).toHaveValue('Công ty An Phát')
    expect(within(dialog).getByLabelText(/^Mã số thuế/)).toHaveValue('0101234567')
    expect(within(dialog).getByLabelText(/^Điều khoản thanh toán/)).toHaveValue('NET_30')
    expect(within(dialog).queryByLabelText(/^Dư nợ đầu kỳ/)).not.toBeInTheDocument()
    expect(within(dialog).getByText(/Dư nợ đầu kỳ chỉ được giảm qua chức năng trả nợ đầu kỳ/)).toBeInTheDocument()

    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu thay đổi' }))
    await waitFor(() =>
      expect(svc.update).toHaveBeenCalledWith(1, {
        name: 'Công ty An Phát',
        taxCode: '0101234567',
        phone: '0900000001',
        email: 'anphat@example.com',
        address: 'Hà Nội',
        contactPerson: 'Trần Thị Bình',
        paymentTerm: 'NET_30'
      })
    )
  })
})

describe('lịch sử nhà cung cấp', () => {
  it('hai tab phiếu nhập và phiếu chi, xem chi tiết phiếu chi và phiếu nhập', async () => {
    renderPage()
    const row = await rowOf('Công ty An Phát')
    await userEvent.click(within(row).getByRole('button', { name: 'Lịch sử nhà cung cấp' }))
    const dialog = await screen.findByRole('dialog', { name: 'Lịch sử nhà cung cấp' })

    const poRow = await rowOf('PN-001', dialog)
    expect(within(poRow).getByText('Hoàn tất')).toBeInTheDocument()
    expect(within(poRow).getByText('Trả một phần')).toBeInTheDocument()
    expect(within(await rowOf('PN-004', dialog)).getByText('Đã hủy')).toBeInTheDocument()
    expect(svc.getPurchaseOrders).toHaveBeenCalledWith(1, 0, 10)

    await userEvent.click(within(poRow).getByRole('button', { name: 'Xem chi tiết phiếu nhập' }))
    expect(screen.getByTestId('po-detail')).toHaveTextContent('11 PN-001')

    await userEvent.click(within(dialog).getByRole('tab', { name: /Phiếu chi/ }))
    const paymentRow = await rowOf('PC-0031', dialog)
    expect(within(paymentRow).getByText('Chuyển khoản')).toBeInTheDocument()
    expect(within(paymentRow).getByText('Trả phiếu nhập')).toBeInTheDocument()
    expect(within(await rowOf('PC-0032', dialog)).getByText('Trả nợ đầu kỳ')).toBeInTheDocument()

    await userEvent.click(within(paymentRow).getByRole('button', { name: 'Xem chi tiết phiếu chi' }))
    const detail = await screen.findByRole('dialog', { name: 'Chi tiết phiếu chi' })
    await waitFor(() => expect(svc.getPaymentDetail).toHaveBeenCalledWith(31))
    expect(await within(detail).findByText('Kế toán 1')).toBeInTheDocument()
    expect(within(detail).getByText('Tổng đã phân bổ')).toBeInTheDocument()
  })
})

describe('công nợ phải trả', () => {
  it('xem chi tiết công nợ rồi trả tiền phiếu nhập; xong thì đóng cả hai hộp và tải lại', async () => {
    svc.createPayment.mockImplementation(() => ok({ code: 'PC-0040' }, 'Tạo phiếu chi thành công'))
    renderPage()
    await rowOf('Công ty An Phát')
    await userEvent.click(screen.getByRole('tab', { name: 'Công nợ phải trả' }))
    const debtRow = await rowOf('Công ty An Phát')
    expect(within(debtRow).getByText('NCC-00001')).toBeInTheDocument()
    await userEvent.click(within(debtRow).getByRole('button', { name: 'Xem chi tiết công nợ' }))

    const detail = await screen.findByRole('dialog', { name: 'Chi tiết công nợ' })
    expect(await within(detail).findByText('PN-002')).toBeInTheDocument()
    expect(within(detail).getByText('Số phiếu còn nợ')).toBeInTheDocument()
    expect(within(detail).getByRole('button', { name: 'Trả nợ đầu kỳ' })).toBeEnabled()

    const debtCalls = svc.getDebts.mock.calls.length
    await userEvent.click(within(detail).getByRole('button', { name: 'Trả tiền phiếu nhập' }))
    const payment = await screen.findByRole('dialog', { name: 'Trả tiền nhà cung cấp' })
    await within(payment).findByText('Nợ phiếu nhập còn lại: 1.000.000 đ')
    await userEvent.click(within(payment).getByRole('button', { name: 'Xác nhận trả tiền' }))

    await waitFor(() => expect(svc.createPayment).toHaveBeenCalled())
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    await waitFor(() => expect(svc.getDebts.mock.calls.length).toBeGreaterThan(debtCalls))
  })
})
