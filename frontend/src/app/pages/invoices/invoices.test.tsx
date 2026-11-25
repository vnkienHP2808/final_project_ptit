// Test trang Hóa đơn: mock service và quyền, bọc ToastProvider + ConfirmProvider giống Root.tsx
import { act, renderHook, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import type { RoleCode } from '@/shared/types/auth.type'
import type { Customer } from '@/shared/types/customer.type'
import type { InitTransferResponse, InvoiceDetail, InvoiceSummary } from '@/shared/types/invoice.type'
import useInvoiceActions from './hooks/use-invoice-actions'
import InvoicesPage from './index'

const svc = vi.hoisted(() => ({
  getList: vi.fn(),
  getDetail: vi.fn(),
  createCash: vi.fn(),
  initTransfer: vi.fn(),
  confirmTransfer: vi.fn(),
  cancelTransfer: vi.fn(),
  getReturnable: vi.fn(),
  createReturn: vi.fn(),
  getReturns: vi.fn(),
  customerList: vi.fn(),
  getPos: vi.fn()
}))
const auth = vi.hoisted(() => ({ roles: ['SALES_STAFF'] as RoleCode[] }))

vi.mock('@/shared/services/invoice.service', () => ({
  default: {
    getList: svc.getList,
    getDetail: svc.getDetail,
    createCash: svc.createCash,
    initTransfer: svc.initTransfer,
    confirmTransfer: svc.confirmTransfer,
    cancelTransfer: svc.cancelTransfer,
    getReturnable: svc.getReturnable,
    createReturn: svc.createReturn,
    getReturns: svc.getReturns
  }
}))
vi.mock('@/shared/services/customer.service', () => ({
  default: { getList: svc.customerList, getPos: svc.getPos }
}))
vi.mock('@/shared/services/product.service', () => ({ default: { getVariantPos: vi.fn() } }))
vi.mock('@/shared/hook/useWarehouseOptions', () => ({
  default: () => ({ warehouses: [], defaultWarehouse: undefined, isLoading: false, loadError: null, reload: vi.fn() })
}))
vi.mock('@/shared/hook/useAuthenHook', () => ({ default: () => ({ user: { roles: auth.roles } }) }))

const page = <T,>(content: T[]) => ({
  data: { data: { content, totalElements: content.length, totalPages: 1 } }
})

const INVOICES: InvoiceSummary[] = [
  {
    id: 11,
    code: 'HD-000011',
    customerName: 'Nguyễn Văn An',
    customerPhone: '0900000001',
    warehouseName: 'Kho chính',
    type: 'SALE',
    paymentMethod: 'CASH',
    subtotal: 1_000_000,
    discountAmount: 0,
    taxAmount: 100_000,
    totalAmount: 1_250_000,
    status: 'COMPLETED',
    createdAt: '2026-10-30T08:15:00',
    createdByName: 'Thu ngân'
  },
  {
    id: 12,
    code: 'HD-000012',
    customerName: '',
    customerPhone: null,
    warehouseName: 'Kho chính',
    type: 'SALE',
    paymentMethod: 'TRANSFER',
    subtotal: 500_000,
    discountAmount: 0,
    taxAmount: 50_000,
    totalAmount: 550_000,
    status: 'DRAFT',
    createdAt: '2026-10-31T09:00:00',
    createdByName: 'Thu ngân'
  },
  {
    id: 13,
    code: 'HD-000013',
    customerName: 'Trần Thị Bình',
    customerPhone: null,
    warehouseName: 'Kho chính',
    type: 'SALE',
    paymentMethod: 'TRANSFER',
    subtotal: 200_000,
    discountAmount: 0,
    taxAmount: 20_000,
    totalAmount: 220_000,
    status: 'CANCELLED',
    createdAt: '2026-10-31T10:00:00',
    createdByName: null
  }
]

const DETAIL: InvoiceDetail = {
  id: 11,
  code: 'HD-000011',
  type: 'SALE',
  customerName: 'Nguyễn Văn An',
  customerPhone: '0900000001',
  warehouseName: 'Kho chính',
  subtotal: 1_200_000,
  discountAmount: 60_000,
  taxAmount: 110_000,
  totalAmount: 1_250_000,
  paymentMethod: 'CASH',
  status: 'COMPLETED',
  createdAt: '2026-10-30T08:15:00',
  createdByName: 'Thu ngân',
  earnedPoints: 125,
  originalInvoiceId: null,
  originalInvoiceCode: null,
  returnReason: null,
  items: [
    {
      id: 1,
      originalInvoiceItemId: null,
      variantId: 1,
      sku: 'AO-TRANG-M',
      variantName: 'Áo thun trắng M',
      quantity: 2,
      unitPrice: 600_000,
      discountRate: 5,
      discountAmount: 60_000,
      taxRate: 10,
      taxAmount: 110_000,
      lineTotal: 1_250_000
    }
  ],
  stockWarnings: []
}

const CUSTOMERS: Customer[] = [
  {
    id: 7,
    code: 'KH-00007',
    name: 'Lê Thị Lan',
    phone: '0911222333',
    email: null,
    address: null,
    customerGroup: 'VIP',
    customerGroupPolicyId: 3,
    point: 10,
    note: ''
  }
]

const renderPage = () =>
  render(
    <ToastProvider>
      <ConfirmProvider>
        <InvoicesPage />
      </ConfirmProvider>
    </ToastProvider>
  )

const lastListFilters = () => svc.getList.mock.calls[svc.getList.mock.calls.length - 1][2]

beforeEach(() => {
  vi.clearAllMocks()
  auth.roles = ['SALES_STAFF']
  svc.getList.mockResolvedValue(page(INVOICES))
  svc.customerList.mockResolvedValue(page(CUSTOMERS))
  svc.getReturns.mockResolvedValue({ data: { data: [] } })
})

describe('bảng hóa đơn', () => {
  it('shows the code in mono, status badges and the total as money', async () => {
    renderPage()
    const code = await screen.findByText('HD-000011')
    expect(code).toHaveClass('sb-mono')
    const row = code.closest('tr') as HTMLElement
    const badge = (el: HTMLElement) => el.closest('.sb-badge')
    expect(badge(within(row).getByText('Hoàn tất'))).not.toBeNull()
    expect(badge(within(row).getByText('Tiền mặt'))).not.toBeNull()
    expect(within(row).getByText('1.250.000').closest('.sb-money')).not.toBeNull()
    expect(badge(screen.getByText('Đã hủy'))).not.toBeNull()
    expect(badge(screen.getByText('Chờ thanh toán'))).not.toBeNull()
    // Khách để trống thì hiện "Khách lẻ"
    const draftRow = screen.getByText('HD-000012').closest('tr') as HTMLElement
    expect(within(draftRow).getByText('Khách lẻ')).toBeInTheDocument()
  })

  it('only offers confirm/cancel on transfer invoices still waiting for payment', async () => {
    renderPage()
    const done = (await screen.findByText('HD-000011')).closest('tr') as HTMLElement
    expect(within(done).queryByRole('button', { name: 'Hủy hóa đơn chờ chuyển khoản' })).toBeNull()
    const draft = screen.getByText('HD-000012').closest('tr') as HTMLElement
    expect(within(draft).getByRole('button', { name: 'Hủy hóa đơn chờ chuyển khoản' })).toBeInTheDocument()
    expect(within(draft).getByRole('button', { name: 'Xác nhận đã nhận tiền chuyển khoản' })).toBeInTheDocument()
  })

  it('changes page size through the pager and goes back to the first page', async () => {
    renderPage()
    await screen.findByText('HD-000011')
    await userEvent.selectOptions(screen.getByLabelText('Số dòng mỗi trang'), '20')
    await waitFor(() => expect(svc.getList).toHaveBeenLastCalledWith(0, 20, {}))
  })

  it('shows an error with a retry button when the list fails to load', async () => {
    svc.getList.mockRejectedValueOnce(new Error('Lỗi mạng'))
    renderPage()
    expect(await screen.findByText('Không tải được danh sách hóa đơn')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Thử lại' }))
    expect(await screen.findByText('HD-000011')).toBeInTheDocument()
  })

  it('hides the POS buttons from users without invoice permission', async () => {
    auth.roles = ['ACCOUNTANT']
    svc.getList.mockResolvedValue(page([]))
    renderPage()
    expect(await screen.findByText('Chưa có hóa đơn nào trong khoảng thời gian này')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Bán hàng' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Bán đơn đầu tiên' })).toBeNull()
  })

  it('shows the POS button to sales staff', async () => {
    renderPage()
    await screen.findByText('HD-000011')
    expect(screen.getByRole('button', { name: 'Bán hàng' })).toBeInTheDocument()
  })
})

describe('bộ lọc', () => {
  it('filters by payment method through the list hook', async () => {
    renderPage()
    await screen.findByText('HD-000011')
    await userEvent.selectOptions(screen.getByLabelText('Thanh toán'), 'TRANSFER')
    await waitFor(() => expect(lastListFilters()).toEqual({ paymentMethod: 'TRANSFER' }))
  })

  it('applies a typed date range as from/to (to = next day, exclusive)', async () => {
    renderPage()
    await screen.findByText('HD-000011')
    await userEvent.type(screen.getByLabelText('Từ ngày'), '01/10/2026')
    await userEvent.type(screen.getByLabelText('Đến ngày'), '31/10/2026')
    await userEvent.tab()
    await waitFor(() => expect(lastListFilters().from).toBeDefined())
    const { from, to } = lastListFilters()
    expect(new Date(from).getDate()).toBe(1)
    expect(new Date(to).getMonth()).toBe(10) // 01/11 là mốc loại trừ
    expect(new Date(to).getDate()).toBe(1)
    // Ô ngày đầu vẫn giữ giá trị khi chưa nhập ngày cuối
    expect(screen.getByLabelText('Từ ngày')).toHaveValue('01/10/2026')
  })

  it('"Xóa lọc" also clears a half-typed invalid date', async () => {
    renderPage()
    await screen.findByText('HD-000011')
    const reset = screen.getByRole('button', { name: 'Xóa lọc' })
    expect(reset).toBeDisabled()

    const from = screen.getByLabelText('Từ ngày')
    await userEvent.type(from, '31/02/2026')
    await userEvent.tab()
    expect(from).toHaveAttribute('aria-invalid', 'true')
    expect(reset).toBeEnabled()

    const callsBefore = svc.getList.mock.calls.length
    await userEvent.click(reset)
    expect(from).toHaveValue('')
    expect(from).not.toHaveAttribute('aria-invalid')
    await waitFor(() => expect(svc.getList.mock.calls.length).toBeGreaterThan(callsBefore))
    expect(lastListFilters()).toEqual({})
  })

  it('"Xóa lọc" resets every filter', async () => {
    renderPage()
    await screen.findByText('HD-000011')
    await userEvent.selectOptions(screen.getByLabelText('Thanh toán'), 'CASH')
    await waitFor(() => expect(lastListFilters()).toEqual({ paymentMethod: 'CASH' }))
    await userEvent.click(screen.getByRole('button', { name: 'Xóa lọc' }))
    await waitFor(() => expect(lastListFilters()).toEqual({}))
    expect(screen.getByLabelText('Thanh toán')).toHaveValue('')
  })

  it('searches customers on the server and filters by the chosen one', async () => {
    renderPage()
    await screen.findByText('HD-000011')
    const box = screen.getByRole('combobox', { name: 'Khách hàng' })
    await userEvent.type(box, 'Lan')
    await waitFor(() => expect(svc.customerList).toHaveBeenCalledWith(0, 20, 'Lan'))
    await userEvent.click(await screen.findByRole('option', { name: 'Lê Thị Lan · 0911222333' }))
    await waitFor(() => expect(lastListFilters()).toEqual({ customerId: 7 }))
    expect(box).toHaveValue('Lê Thị Lan · 0911222333')
  })
})

describe('thao tác hóa đơn', () => {
  it('cancels a waiting transfer only after the danger confirmation', async () => {
    svc.cancelTransfer.mockResolvedValue({ data: { message: 'Đã hủy hóa đơn', data: null } })
    renderPage()
    const row = (await screen.findByText('HD-000012')).closest('tr') as HTMLElement

    await userEvent.click(within(row).getByRole('button', { name: 'Hủy hóa đơn chờ chuyển khoản' }))
    let dialog = await screen.findByRole('dialog', { name: 'Hủy hóa đơn chờ chuyển khoản?' })
    expect(within(dialog).getByRole('button', { name: 'Hủy hóa đơn' })).toHaveClass('sb-btn--danger')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Giữ lại' }))
    expect(svc.cancelTransfer).not.toHaveBeenCalled()

    await userEvent.click(within(row).getByRole('button', { name: 'Hủy hóa đơn chờ chuyển khoản' }))
    dialog = await screen.findByRole('dialog', { name: 'Hủy hóa đơn chờ chuyển khoản?' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Hủy hóa đơn' }))
    await waitFor(() => expect(svc.cancelTransfer).toHaveBeenCalledWith(12))
    expect(await screen.findByText('Đã hủy hóa đơn')).toBeInTheDocument()
  })

  it('confirms a transfer and opens the completed invoice', async () => {
    svc.confirmTransfer.mockResolvedValue({ data: { message: 'Đã xác nhận', data: DETAIL } })
    renderPage()
    const row = (await screen.findByText('HD-000012')).closest('tr') as HTMLElement
    await userEvent.click(within(row).getByRole('button', { name: 'Xác nhận đã nhận tiền chuyển khoản' }))
    const dialog = await screen.findByRole('dialog', { name: 'Xác nhận đã nhận đủ tiền chuyển khoản?' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Xác nhận đã nhận tiền' }))
    await waitFor(() => expect(svc.confirmTransfer).toHaveBeenCalledWith(12))
    expect(await screen.findByRole('dialog', { name: 'Chi tiết hóa đơn' })).toBeInTheDocument()
  })

  it('shows invoice detail with a summary row equal to the invoice total', async () => {
    svc.getDetail.mockResolvedValue({ data: { data: DETAIL } })
    renderPage()
    const row = (await screen.findByText('HD-000011')).closest('tr') as HTMLElement
    await userEvent.click(within(row).getByRole('button', { name: 'Xem chi tiết hóa đơn' }))
    const dialog = await screen.findByRole('dialog', { name: 'Chi tiết hóa đơn' })
    expect(svc.getDetail).toHaveBeenCalledWith(11)
    expect(within(dialog).getByText('AO-TRANG-M')).toHaveClass('sb-mono')
    const tfoot = dialog.querySelector('tfoot') as HTMLElement
    expect(tfoot).not.toBeNull()
    const total = within(tfoot).getByText('Tổng cộng').parentElement as HTMLElement
    expect(total).toHaveTextContent('1.250.000')
    expect(within(dialog).getByText('Hoàn tất').closest('.sb-badge')).not.toBeNull()
    expect(within(dialog).getByText('+125 điểm')).toBeInTheDocument()
    // Hóa đơn đã hoàn tất thì không còn nút xác nhận/hủy
    expect(within(dialog).queryByRole('button', { name: 'Hủy hóa đơn' })).toBeNull()
    await userEvent.click(within(dialog).getAllByRole('button', { name: 'Đóng' })[0])
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Chi tiết hóa đơn' })).toBeNull())
  })
})

describe('polling QR chuyển khoản', () => {
  const wrapper = ({ children }: { children: ReactNode }) => (
    <ToastProvider>
      <ConfirmProvider>{children}</ConfirmProvider>
    </ToastProvider>
  )
  const INFO: InitTransferResponse = {
    invoiceId: 12,
    invoiceCode: 'HD-000012',
    qrPayload: '000201...',
    amount: 550_000,
    totalAmount: 550_000,
    description: 'HD-000012',
    expiresAt: '2099-01-01T00:00:00Z'
  }

  afterEach(() => vi.useRealTimers())

  it('checks every 5 seconds and opens the invoice once the customer has paid', async () => {
    vi.useFakeTimers()
    const onReload = vi.fn()
    svc.getDetail.mockResolvedValueOnce({ data: { data: { ...DETAIL, id: 12, status: 'DRAFT' } } })
    svc.getDetail.mockResolvedValueOnce({ data: { data: { ...DETAIL, id: 12, status: 'COMPLETED' } } })
    const { result } = renderHook(() => useInvoiceActions({ onReload }), { wrapper })

    act(() => result.current.handleTransferCreated(INFO))
    expect(result.current.transferInfo).toEqual(INFO)
    onReload.mockClear()

    await act(() => vi.advanceTimersByTimeAsync(5000))
    expect(svc.getDetail).toHaveBeenCalledTimes(1)
    expect(result.current.transferInfo).toEqual(INFO)

    await act(() => vi.advanceTimersByTimeAsync(5000))
    expect(svc.getDetail).toHaveBeenCalledTimes(2)
    expect(result.current.transferInfo).toBeNull()
    expect(result.current.detailInvoice?.status).toBe('COMPLETED')
    expect(onReload).toHaveBeenCalledTimes(1)

    // Đã đóng QR thì dừng polling
    await act(() => vi.advanceTimersByTimeAsync(15000))
    expect(svc.getDetail).toHaveBeenCalledTimes(2)
  })
})
