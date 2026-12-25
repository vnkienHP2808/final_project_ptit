// Test trang Đối soát ngân hàng: mock service, bọc ToastProvider + ConfirmProvider giống Root.tsx
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import type { BankTransactionDetail, BankTransactionSummary } from '@/shared/types/bank-transaction.type'
import type { InvoiceSummary } from '@/shared/types/invoice.type'
import BankTransactionsPage from './index'

const svc = vi.hoisted(() => ({
  getList: vi.fn(),
  getDetail: vi.fn(),
  resolve: vi.fn(),
  invoiceList: vi.fn()
}))

vi.mock('@/shared/services/bank-transaction.service', () => ({
  default: { getList: svc.getList, getDetail: svc.getDetail, resolve: svc.resolve }
}))
vi.mock('@/shared/services/invoice.service', () => ({ default: { getList: svc.invoiceList } }))

const page = <T,>(content: T[]) => ({
  data: { data: { content, totalElements: content.length, totalPages: 1 } }
})

const TX_UNMATCHED: BankTransactionSummary = {
  id: 1,
  referenceCode: 'FT26300001',
  accountNumber: '0123456789',
  amount: 550_000,
  content: 'SBM HD-000012 thanh toan',
  paymentCode: 'SBM12',
  bankTime: '2026-10-30T09:15:00',
  status: 'UNMATCHED',
  invoiceId: null,
  note: null
}

const TX_MATCHED: BankTransactionSummary = {
  id: 2,
  referenceCode: null,
  accountNumber: null,
  amount: 1_250_000,
  content: null,
  paymentCode: null,
  bankTime: null,
  status: 'MATCHED',
  invoiceId: 11,
  note: null
}

const TX_REFUND: BankTransactionSummary = {
  id: 3,
  referenceCode: 'FT26300003',
  accountNumber: '0123456789',
  amount: 220_000,
  content: 'SBM HD-000013',
  paymentCode: 'SBM13',
  bankTime: '2026-10-31T10:00:00',
  status: 'NEEDS_REFUND',
  invoiceId: 13,
  note: 'Hóa đơn đã hủy'
}

const TRANSACTIONS = [TX_UNMATCHED, TX_MATCHED, TX_REFUND]

const detailOf = (tx: BankTransactionSummary, invoice?: Partial<BankTransactionDetail>): BankTransactionDetail => ({
  bankTransactionSummary: tx,
  invoiceCode: null,
  invoiceStatus: null,
  invoiceTotalAmount: null,
  ...invoice
})

const invoice = (id: number, totalAmount: number, status: InvoiceSummary['status'] = 'DRAFT'): InvoiceSummary => ({
  id,
  code: `HD-0000${id}`,
  customerName: id === 21 ? 'Nguyễn Văn An' : 'Trần Thị Bình',
  customerPhone: id === 21 ? '0900000001' : null,
  warehouseName: 'Kho chính',
  type: 'SALE',
  paymentMethod: 'TRANSFER',
  subtotal: totalAmount,
  discountAmount: 0,
  taxAmount: 0,
  totalAmount,
  status,
  createdAt: '2026-10-30T09:00:00',
  createdByName: null
})

// HD-000021 khớp số tiền giao dịch 1, HD-000022 lệch 50.000 đ, HD-000023 đã hủy (không được hiện)
const INVOICES = [invoice(21, 550_000), invoice(22, 500_000, 'COMPLETED'), invoice(23, 550_000, 'CANCELLED')]

const renderPage = () =>
  render(
    <ToastProvider>
      <ConfirmProvider>
        <BankTransactionsPage />
      </ConfirmProvider>
    </ToastProvider>
  )

const lastListFilters = () => svc.getList.mock.calls[svc.getList.mock.calls.length - 1][2]
const rowOf = (text: string) => screen.getByText(text).closest('tr') as HTMLElement

const openDetail = async (tx: BankTransactionSummary, invoiceInfo?: Partial<BankTransactionDetail>) => {
  svc.getDetail.mockResolvedValue({ data: { data: detailOf(tx, invoiceInfo) } })
  await screen.findByText('FT26300001')
  const label = tx.referenceCode ?? `#${tx.id}`
  const row = rowOf(label)
  await userEvent.click(within(row).getByRole('button', { name: /Xem chi tiết/ }))
  return screen.findByRole('dialog', { name: 'Chi tiết giao dịch ngân hàng' })
}

const openAssign = async () => {
  const detail = await openDetail(TX_UNMATCHED)
  await userEvent.click(within(detail).getByRole('button', { name: 'Gán hóa đơn' }))
  return screen.findByRole('dialog', { name: 'Gán giao dịch với hóa đơn' })
}

beforeEach(() => {
  vi.clearAllMocks()
  svc.getList.mockResolvedValue(page(TRANSACTIONS))
  svc.invoiceList.mockResolvedValue(page(INVOICES))
})

describe('bảng giao dịch', () => {
  it('shows status badges, amounts as money and the assigned invoice', async () => {
    renderPage()
    const ref = await screen.findByText('FT26300001')
    expect(ref).toHaveClass('sb-mono')
    const row = ref.closest('tr') as HTMLElement
    expect(within(row).getByText('Chờ đối soát').closest('.sb-badge')).not.toBeNull()
    const money = within(row).getByText('550.000').closest('.sb-money')
    expect(money).toHaveClass('sb-money--positive')
    expect(within(row).getByText('Chưa gán')).toBeInTheDocument()
    expect(within(row).getByText('30/10/2026 09:15')).toBeInTheDocument()

    const matched = rowOf('#2')
    expect(within(matched).getByText('Đã khớp').closest('.sb-badge')).not.toBeNull()
    expect(within(matched).getByText('HĐ #11')).toBeInTheDocument()
    expect(within(matched).getByText('Chưa rõ tài khoản')).toBeInTheDocument()
    expect(within(rowOf('FT26300003')).getByText('Cần hoàn tiền').closest('.sb-badge')).not.toBeNull()
    expect(screen.getByText('3 giao dịch')).toBeInTheDocument()
  })

  it('labels the detail button by whether the transaction can still be resolved', async () => {
    renderPage()
    await screen.findByText('FT26300001')
    expect(within(rowOf('FT26300001')).getByRole('button', { name: 'Xem chi tiết và xử lý' })).toBeInTheDocument()
    expect(within(rowOf('#2')).getByRole('button', { name: 'Xem chi tiết' })).toBeInTheDocument()
  })

  it('changes page size through the pager and goes back to the first page', async () => {
    renderPage()
    await screen.findByText('FT26300001')
    await userEvent.selectOptions(screen.getByLabelText('Số dòng mỗi trang'), '20')
    await waitFor(() => expect(svc.getList).toHaveBeenLastCalledWith(0, 20, {}))
  })

  it('shows an empty state when nothing matches', async () => {
    svc.getList.mockResolvedValue(page([]))
    renderPage()
    expect(await screen.findByText('Chưa có giao dịch nào phù hợp bộ lọc')).toBeInTheDocument()
  })

  it('shows an error with a retry button when the list fails to load', async () => {
    svc.getList.mockRejectedValueOnce(new Error('Lỗi mạng'))
    renderPage()
    expect(await screen.findByText('Không tải được danh sách giao dịch ngân hàng')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Thử lại' }))
    expect(await screen.findByText('FT26300001')).toBeInTheDocument()
  })
})

describe('bộ lọc', () => {
  it('filters by status', async () => {
    renderPage()
    await screen.findByText('FT26300001')
    await userEvent.selectOptions(screen.getByLabelText('Trạng thái'), 'NEEDS_REFUND')
    await waitFor(() => expect(lastListFilters()).toEqual({ status: 'NEEDS_REFUND' }))
  })

  it('filters by one typed transaction day sent as YYYY-MM-DD', async () => {
    renderPage()
    await screen.findByText('FT26300001')
    await userEvent.type(screen.getByLabelText('Ngày giao dịch'), '15/10/2026')
    await userEvent.tab()
    await waitFor(() => expect(lastListFilters()).toEqual({ date: '2026-10-15' }))
  })

  it('does not apply an invalid date, shows the error and keeps the previous filter', async () => {
    renderPage()
    await screen.findByText('FT26300001')
    const date = screen.getByLabelText('Ngày giao dịch')
    await userEvent.type(date, '15/10/2026')
    await userEvent.tab()
    await waitFor(() => expect(lastListFilters()).toEqual({ date: '2026-10-15' }))
    const callsBefore = svc.getList.mock.calls.length

    await userEvent.clear(date)
    await userEvent.type(date, '31/02/2026')
    await userEvent.tab()
    expect(date).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByText('Ngày không hợp lệ, nhập theo dạng DD/MM/YYYY')).toBeInTheDocument()
    expect(svc.getList.mock.calls.length).toBe(callsBefore)
    expect(lastListFilters()).toEqual({ date: '2026-10-15' })
  })

  it('"Xóa lọc" clears every filter and a half-typed invalid date', async () => {
    renderPage()
    await screen.findByText('FT26300001')
    const reset = screen.getByRole('button', { name: 'Xóa lọc' })
    expect(reset).toBeDisabled()

    await userEvent.selectOptions(screen.getByLabelText('Trạng thái'), 'MATCHED')
    await waitFor(() => expect(lastListFilters()).toEqual({ status: 'MATCHED' }))
    const date = screen.getByLabelText('Ngày giao dịch')
    await userEvent.type(date, '99/99/2026')
    await userEvent.tab()
    expect(date).toHaveAttribute('aria-invalid', 'true')

    await userEvent.click(reset)
    await waitFor(() => expect(lastListFilters()).toEqual({}))
    expect(date).toHaveValue('')
    expect(date).not.toHaveAttribute('aria-invalid')
    expect(screen.queryByText('Ngày không hợp lệ, nhập theo dạng DD/MM/YYYY')).toBeNull()
    expect(screen.getByLabelText('Trạng thái')).toHaveValue('')
  })
})

describe('chi tiết giao dịch', () => {
  it('shows the transaction and its assigned invoice, without actions once matched', async () => {
    renderPage()
    const dialog = await openDetail(TX_MATCHED, {
      invoiceCode: 'HD-000011',
      invoiceStatus: 'COMPLETED',
      invoiceTotalAmount: 1_250_000
    })
    expect(svc.getDetail).toHaveBeenCalledWith(2)
    expect(within(dialog).getByText('Giao dịch đã được đối soát và khớp với hóa đơn.')).toBeInTheDocument()
    expect(within(dialog).getByText('HD-000011')).toHaveClass('sb-mono')
    expect(within(dialog).getByText('Hoàn tất').closest('.sb-badge')).not.toBeNull()
    expect(within(dialog).getByText('Đã khớp').closest('.sb-badge')).not.toBeNull()
    expect(within(dialog).getByText('Khớp số tiền')).toBeInTheDocument()
    expect(within(dialog).queryByRole('button', { name: 'Gán hóa đơn' })).toBeNull()
    expect(within(dialog).queryByRole('button', { name: 'Đánh dấu đã hoàn tiền' })).toBeNull()
  })

  it('shows the mismatch direction when the invoice total differs', async () => {
    renderPage()
    const dialog = await openDetail(TX_REFUND, {
      invoiceCode: 'HD-000013',
      invoiceStatus: 'CANCELLED',
      invoiceTotalAmount: 200_000
    })
    expect(within(dialog).getByText('Giao dịch cần hoàn tiền')).toBeInTheDocument()
    expect(within(dialog).getByText(/Thừa 20\.000 đ/)).toBeInTheDocument()
    expect(within(dialog).getByText('Số tiền giao dịch lệch tổng tiền hóa đơn')).toBeInTheDocument()
  })

  it('asks before reassigning a transaction that already has an invoice', async () => {
    renderPage()
    const dialog = await openDetail(TX_REFUND, {
      invoiceCode: 'HD-000013',
      invoiceStatus: 'CANCELLED',
      invoiceTotalAmount: 220_000
    })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Gán hóa đơn' }))
    expect(within(dialog).getByText('Giao dịch này đã được gán hóa đơn')).toBeInTheDocument()
    expect(screen.queryByRole('dialog', { name: 'Gán giao dịch với hóa đơn' })).toBeNull()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Xác nhận gán lại hóa đơn' }))
    expect(await screen.findByRole('dialog', { name: 'Gán giao dịch với hóa đơn' })).toBeInTheDocument()
  })
})

describe('hoàn tiền', () => {
  it('marks refunded only after the confirmation, then closes the detail and reloads', async () => {
    svc.resolve.mockResolvedValue({ data: { message: 'Xử lý giao dịch ngân hàng thành công', data: null } })
    renderPage()
    const dialog = await openDetail(TX_REFUND)

    await userEvent.click(within(dialog).getByRole('button', { name: 'Đánh dấu đã hoàn tiền' }))
    let confirm = await screen.findByRole('dialog', { name: 'Đánh dấu giao dịch đã hoàn tiền?' })
    expect(confirm).toHaveTextContent('Chỉ xác nhận sau khi đã thực hiện chuyển khoản hoàn tiền cho khách.')
    expect(confirm).toHaveTextContent('220.000 đ')
    await userEvent.click(within(confirm).getByRole('button', { name: 'Để sau' }))
    expect(svc.resolve).not.toHaveBeenCalled()

    const listCalls = svc.getList.mock.calls.length
    await userEvent.click(within(dialog).getByRole('button', { name: 'Đánh dấu đã hoàn tiền' }))
    confirm = await screen.findByRole('dialog', { name: 'Đánh dấu giao dịch đã hoàn tiền?' })
    await userEvent.click(within(confirm).getByRole('button', { name: 'Xác nhận đã hoàn tiền' }))
    await waitFor(() => expect(svc.resolve).toHaveBeenCalledWith(3, { action: 'MARK_REFUNDED' }))
    expect(await screen.findByText('Xử lý giao dịch ngân hàng thành công')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Chi tiết giao dịch ngân hàng' })).toBeNull())
    await waitFor(() => expect(svc.getList.mock.calls.length).toBeGreaterThan(listCalls))
  })
})

describe('gán hóa đơn', () => {
  it('loads transfer invoices and hides cancelled ones', async () => {
    renderPage()
    const dialog = await openAssign()
    expect(svc.invoiceList).toHaveBeenCalledWith(0, 100, { paymentMethod: 'TRANSFER' })
    expect(await within(dialog).findByText('HD-000021')).toHaveClass('sb-mono')
    expect(within(dialog).getByText('HD-000022')).toBeInTheDocument()
    expect(within(dialog).queryByText('HD-000023')).toBeNull()
    expect(within(dialog).getByRole('button', { name: 'Gán hóa đơn' })).toBeDisabled()
  })

  it('sends exactly the one invoice id that is selected', async () => {
    svc.resolve.mockResolvedValue({ data: { message: 'Xử lý giao dịch ngân hàng thành công', data: null } })
    renderPage()
    const dialog = await openAssign()
    await within(dialog).findByText('HD-000021')

    // Chọn hóa đơn lệch trước rồi đổi sang hóa đơn khớp: chỉ hóa đơn chọn sau cùng được gửi
    await userEvent.click(within(dialog).getByRole('radio', { name: 'Chọn hóa đơn HD-000022' }))
    await userEvent.click(rowOf('HD-000021'))
    expect(within(dialog).getByRole('radio', { name: 'Chọn hóa đơn HD-000021' })).toBeChecked()
    expect(within(dialog).getByRole('radio', { name: 'Chọn hóa đơn HD-000022' })).not.toBeChecked()
    expect(within(dialog).getByText('Số tiền khớp với hóa đơn HD-000021')).toBeInTheDocument()

    const submit = within(dialog).getByRole('button', { name: 'Gán hóa đơn' })
    expect(submit).toBeEnabled()
    await userEvent.click(submit)
    await waitFor(() =>
      expect(svc.resolve).toHaveBeenCalledWith(1, {
        action: 'ASSIGN_INVOICE',
        invoiceId: 21,
        acceptAmountMismatch: false,
        note: undefined
      })
    )
    expect(svc.resolve).toHaveBeenCalledTimes(1)
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Gán giao dịch với hóa đơn' })).toBeNull())
  })

  it('shows the selected invoice total against the transaction amount', async () => {
    renderPage()
    const dialog = await openAssign()
    await within(dialog).findByText('HD-000021')
    const summary = within(dialog).getByTestId('assign-amount-summary')
    expect(within(summary).getByText('Số tiền giao dịch').parentElement).toHaveTextContent('550.000')
    expect(within(summary).getByText('Hóa đơn đã chọn').parentElement).toHaveTextContent('—')

    await userEvent.click(within(dialog).getByRole('radio', { name: 'Chọn hóa đơn HD-000022' }))
    expect(within(summary).getByText('Hóa đơn đã chọn').parentElement).toHaveTextContent('500.000')
    const diff = within(summary).getByText('Chênh lệch').parentElement as HTMLElement
    expect(diff).toHaveTextContent('+50.000')
    expect(diff.querySelector('.sb-money')).toHaveClass('sb-money--positive')
  })

  it('requires accepting the mismatch and a note before assigning a different amount', async () => {
    svc.resolve.mockResolvedValue({ data: { message: 'Xử lý giao dịch ngân hàng thành công', data: null } })
    renderPage()
    const dialog = await openAssign()
    await within(dialog).findByText('HD-000022')
    await userEvent.click(within(dialog).getByRole('radio', { name: 'Chọn hóa đơn HD-000022' }))

    expect(within(dialog).getByText('Số tiền lệch 50.000 đ so với hóa đơn HD-000022')).toBeInTheDocument()
    const submit = within(dialog).getByRole('button', { name: 'Gán hóa đơn' })
    expect(submit).toBeDisabled()

    await userEvent.click(within(dialog).getByRole('checkbox', { name: /Tôi chấp nhận gán dù số tiền lệch/ }))
    expect(submit).toBeDisabled()
    const note = within(dialog).getByLabelText(/Ghi chú/)
    await userEvent.type(note, '  khách chuyển thừa  ')
    expect(submit).toBeEnabled()

    await userEvent.click(submit)
    await waitFor(() =>
      expect(svc.resolve).toHaveBeenCalledWith(1, {
        action: 'ASSIGN_INVOICE',
        invoiceId: 22,
        acceptAmountMismatch: true,
        note: 'khách chuyển thừa'
      })
    )
  })

  it('searches invoices by code, customer name or phone', async () => {
    renderPage()
    const dialog = await openAssign()
    await within(dialog).findByText('HD-000021')
    await userEvent.type(within(dialog).getByRole('searchbox'), '0900000001')
    expect(within(dialog).getByText('HD-000021')).toBeInTheDocument()
    expect(within(dialog).queryByText('HD-000022')).toBeNull()
  })

  it('shows the invoice load error with a retry button', async () => {
    svc.invoiceList.mockRejectedValueOnce(new Error('Lỗi mạng'))
    renderPage()
    const dialog = await openAssign()
    expect(await within(dialog).findByText('Không tải được danh sách hóa đơn')).toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Thử lại' }))
    expect(await within(dialog).findByText('HD-000021')).toBeInTheDocument()
  })
})
