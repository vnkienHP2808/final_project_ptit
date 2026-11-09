// Test hai hộp trả tiền nhà cung cấp: phân bổ FIFO/thủ công vào phiếu nhập và trả nợ đầu kỳ
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import dayjs from 'dayjs'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import type { SupplierDebtDetail, SupplierRef } from '@/shared/types/supplier.type'
import SupplierPaymentModal from './components/supplier-payment-modal'
import SupplierOpeningPaymentModal from './components/supplier-opening-payment-modal'

const svc = vi.hoisted(() => ({
  getDebtDetail: vi.fn(),
  createPayment: vi.fn(),
  payOpeningBalance: vi.fn()
}))

vi.mock('@/shared/services/supplier.service', () => ({
  default: {
    getDebtDetail: svc.getDebtDetail,
    createPayment: svc.createPayment,
    payOpeningBalance: svc.payOpeningBalance
  }
}))

const SUPPLIER: SupplierRef = { id: 5, code: 'NCC-00005', name: 'Công ty An Phát' }

// Hai phiếu còn nợ (tổng 1.000.000 đ) và một phiếu đã trả đủ; PN-002 mới hơn PN-001
const DEBT: SupplierDebtDetail = {
  openingBalance: 2000000,
  totalDebt: 3000000,
  items: [
    {
      id: 12,
      code: 'PN-002',
      date: '2026-10-01',
      dueDate: null,
      totalAmount: 700000,
      paidAmount: 0,
      remainingAmount: 700000
    },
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
      id: 13,
      code: 'PN-000',
      date: '2026-08-01',
      dueDate: null,
      totalAmount: 100000,
      paidAmount: 100000,
      remainingAmount: 0
    }
  ]
}

const ok = <T,>(data: T, message = 'OK') => Promise.resolve({ data: { code: 200, message, data } })
const apiError = (message: string) =>
  Promise.reject(
    Object.assign(new Error(message), { isAxiosError: true, response: { status: 400, data: { message } } })
  )

const TODAY = dayjs().format('YYYY-MM-DD')

const renderPayment = (onSuccess = vi.fn(), onCancel = vi.fn()) => {
  render(
    <ToastProvider>
      <ConfirmProvider>
        <SupplierPaymentModal open supplier={SUPPLIER} onCancel={onCancel} onSuccess={onSuccess} />
      </ConfirmProvider>
    </ToastProvider>
  )
  return { onSuccess, onCancel }
}

const paymentDialog = () => screen.findByRole('dialog', { name: 'Trả tiền nhà cung cấp' })
const submitButton = (dialog: HTMLElement) => within(dialog).getByRole('button', { name: 'Xác nhận trả tiền' })

// Gõ lại toàn bộ ô tiền rồi rời ô để ô tự định dạng và báo lỗi nếu có
const retype = async (input: HTMLElement, text: string) => {
  await userEvent.clear(input)
  if (text) await userEvent.type(input, text)
  await userEvent.tab()
}

const switchToManual = async (dialog: HTMLElement) => {
  await userEvent.click(within(dialog).getByRole('button', { name: 'Phân bổ tay' }))
  return {
    first: within(dialog).getByLabelText('Phân bổ cho PN-001'),
    second: within(dialog).getByLabelText('Phân bổ cho PN-002')
  }
}

beforeEach(() => {
  vi.clearAllMocks()
  svc.getDebtDetail.mockImplementation(() => ok(DEBT))
  svc.createPayment.mockImplementation(() => ok({ code: 'PC-0001' }, 'Tạo phiếu chi thành công'))
  svc.payOpeningBalance.mockImplementation(() => ok({ remainingOpeningBalance: 1500000 }, 'Trả nợ đầu kỳ thành công'))
})

describe('trả tiền phiếu nhập', () => {
  it('nạp nợ phiếu nhập còn lại vào ô số tiền và chỉ liệt kê phiếu còn nợ', async () => {
    renderPayment()
    const dialog = await paymentDialog()
    expect(await within(dialog).findByText('Nợ phiếu nhập còn lại: 1.000.000 đ')).toBeInTheDocument()
    expect(within(dialog).getByLabelText(/^Số tiền trả/)).toHaveValue('1.000.000')
    expect(svc.getDebtDetail).toHaveBeenCalledWith(5)

    await switchToManual(dialog)
    expect(within(dialog).queryByLabelText('Phân bổ cho PN-000')).not.toBeInTheDocument()
  })

  it('FIFO gửi đúng payload, không kèm phân bổ', async () => {
    const { onSuccess } = renderPayment()
    const dialog = await paymentDialog()
    const amount = await within(dialog).findByLabelText(/^Số tiền trả/)
    await retype(amount, '400000')
    await userEvent.selectOptions(within(dialog).getByLabelText(/^Hình thức/), 'TRANSFER')
    await userEvent.type(within(dialog).getByLabelText(/^Ghi chú/), '  Trả đợt 1  ')
    await userEvent.click(submitButton(dialog))

    await waitFor(() =>
      expect(svc.createPayment).toHaveBeenCalledWith({
        supplierId: 5,
        amount: 400000,
        paymentMethod: 'TRANSFER',
        paymentDate: TODAY,
        note: 'Trả đợt 1',
        mode: 'FIFO',
        allocations: undefined
      })
    )
    expect(await screen.findByText('Tạo phiếu chi thành công · Phiếu chi PC-0001')).toBeInTheDocument()
    expect(onSuccess).toHaveBeenCalledTimes(1)
  })

  it('phân bổ tay thiếu so với số tiền trả thì không gửi', async () => {
    renderPayment()
    const dialog = await paymentDialog()
    await within(dialog).findByLabelText(/^Số tiền trả/)
    const { first } = await switchToManual(dialog)
    await retype(first, '300000')
    expect(within(dialog).getByText('Đã phân bổ 300.000 đ')).toBeInTheDocument()
    await userEvent.click(submitButton(dialog))

    expect(await within(dialog).findByText('Tổng tiền phân bổ phải bằng đúng số tiền trả')).toBeInTheDocument()
    expect(svc.createPayment).not.toHaveBeenCalled()
  })

  it('phân bổ tay vượt số tiền trả thì không gửi', async () => {
    renderPayment()
    const dialog = await paymentDialog()
    await retype(await within(dialog).findByLabelText(/^Số tiền trả/), '400000')
    const { first, second } = await switchToManual(dialog)
    await retype(first, '300000')
    await retype(second, '200000')
    await userEvent.click(submitButton(dialog))

    expect(await within(dialog).findByText('Tổng tiền phân bổ phải bằng đúng số tiền trả')).toBeInTheDocument()
    expect(svc.createPayment).not.toHaveBeenCalled()
  })

  it('một phiếu phân bổ quá số còn nợ thì báo đúng phiếu', async () => {
    renderPayment()
    const dialog = await paymentDialog()
    await retype(await within(dialog).findByLabelText(/^Số tiền trả/), '350000')
    const { first } = await switchToManual(dialog)
    await retype(first, '350000')
    await userEvent.click(submitButton(dialog))

    expect(await within(dialog).findByText('Phiếu PN-001 vượt quá số tiền còn nợ')).toBeInTheDocument()
    expect(svc.createPayment).not.toHaveBeenCalled()
  })

  it('chưa phân bổ phiếu nào thì báo lỗi', async () => {
    renderPayment()
    const dialog = await paymentDialog()
    await within(dialog).findByLabelText(/^Số tiền trả/)
    await switchToManual(dialog)
    await userEvent.click(submitButton(dialog))
    expect(await within(dialog).findByText('Vui lòng phân bổ số tiền cho ít nhất một phiếu nhập')).toBeInTheDocument()
    expect(svc.createPayment).not.toHaveBeenCalled()
  })

  it('"Điền theo FIFO" điền phiếu cũ trước và gửi MANUAL đúng phân bổ', async () => {
    renderPayment()
    const dialog = await paymentDialog()
    await retype(await within(dialog).findByLabelText(/^Số tiền trả/), '500000')
    const { first, second } = await switchToManual(dialog)
    await userEvent.click(within(dialog).getByRole('button', { name: 'Điền theo FIFO' }))
    expect(first).toHaveValue('300.000')
    expect(second).toHaveValue('200.000')
    await userEvent.click(submitButton(dialog))

    await waitFor(() =>
      expect(svc.createPayment).toHaveBeenCalledWith({
        supplierId: 5,
        amount: 500000,
        paymentMethod: 'CASH',
        paymentDate: TODAY,
        note: undefined,
        mode: 'MANUAL',
        allocations: [
          { purchaseOrderId: 12, amount: 200000 },
          { purchaseOrderId: 11, amount: 300000 }
        ]
      })
    )
  })

  it('quay lại FIFO thì bỏ phân bổ tay', async () => {
    renderPayment()
    const dialog = await paymentDialog()
    await retype(await within(dialog).findByLabelText(/^Số tiền trả/), '300000')
    const { first } = await switchToManual(dialog)
    await retype(first, '300000')
    await userEvent.click(within(dialog).getByRole('button', { name: 'FIFO (cũ nhất trước)' }))
    expect(within(dialog).queryByLabelText('Phân bổ cho PN-001')).not.toBeInTheDocument()
    await userEvent.click(submitButton(dialog))
    await waitFor(() =>
      expect(svc.createPayment).toHaveBeenCalledWith(expect.objectContaining({ mode: 'FIFO', allocations: undefined }))
    )
  })

  it('số tiền gõ sai thì báo tại ô, khóa nút và không gửi', async () => {
    renderPayment()
    const dialog = await paymentDialog()
    const amount = await within(dialog).findByLabelText(/^Số tiền trả/)
    await retype(amount, '12abc')
    expect(await within(dialog).findByText('Giá trị không hợp lệ')).toBeInTheDocument()
    expect(submitButton(dialog)).toBeDisabled()
    await userEvent.type(amount, '{Enter}')
    expect(svc.createPayment).not.toHaveBeenCalled()

    // Sửa lại đúng thì mở khóa
    await retype(amount, '100000')
    await waitFor(() => expect(submitButton(dialog)).toBeEnabled())
    expect(within(dialog).queryByText('Giá trị không hợp lệ')).not.toBeInTheDocument()
  })

  it('ô phân bổ gõ sai thì báo gần bảng, khóa nút và không gửi', async () => {
    renderPayment()
    const dialog = await paymentDialog()
    await retype(await within(dialog).findByLabelText(/^Số tiền trả/), '300000')
    const { first } = await switchToManual(dialog)
    await retype(first, '3oo000')
    expect(await within(dialog).findByText(/PN-001: Giá trị không hợp lệ/)).toBeInTheDocument()
    expect(submitButton(dialog)).toBeDisabled()
    expect(svc.createPayment).not.toHaveBeenCalled()

    await retype(first, '300000')
    await waitFor(() => expect(submitButton(dialog)).toBeEnabled())
    await userEvent.click(submitButton(dialog))
    await waitFor(() =>
      expect(svc.createPayment).toHaveBeenCalledWith(
        expect.objectContaining({ mode: 'MANUAL', allocations: [{ purchaseOrderId: 11, amount: 300000 }] })
      )
    )
  })

  it('để trống hoặc vượt nợ phiếu nhập thì báo câu lỗi cũ', async () => {
    renderPayment()
    const dialog = await paymentDialog()
    const amount = await within(dialog).findByLabelText(/^Số tiền trả/)
    await retype(amount, '')
    await userEvent.click(submitButton(dialog))
    expect(await within(dialog).findByText('Vui lòng nhập số tiền trả lớn hơn 0')).toBeInTheDocument()

    await retype(amount, '1200000')
    await userEvent.click(submitButton(dialog))
    expect(
      await within(dialog).findByText('Số tiền trả vượt quá nợ phiếu nhập còn lại (1.000.000 đ)')
    ).toBeInTheDocument()
    expect(svc.createPayment).not.toHaveBeenCalled()
  })

  it('ngày trả gõ sai thì không gửi', async () => {
    renderPayment()
    const dialog = await paymentDialog()
    await within(dialog).findByLabelText(/^Số tiền trả/)
    await retype(within(dialog).getByLabelText(/^Ngày trả/), '31/02/2026')
    await userEvent.click(submitButton(dialog))
    expect(await within(dialog).findByText('Ngày trả không hợp lệ')).toBeInTheDocument()
    expect(svc.createPayment).not.toHaveBeenCalled()
  })

  it('lỗi tải công nợ hiện thông báo, Thử lại thì tải lại', async () => {
    svc.getDebtDetail.mockImplementationOnce(() => apiError('Không tìm thấy nhà cung cấp'))
    renderPayment()
    const dialog = await paymentDialog()
    expect(await within(dialog).findByText('Không tải được công nợ của nhà cung cấp')).toBeInTheDocument()
    expect(within(dialog).getByText('Không tìm thấy nhà cung cấp')).toBeInTheDocument()
    expect(submitButton(dialog)).toBeDisabled()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Thử lại' }))
    expect(await within(dialog).findByText('Nợ phiếu nhập còn lại: 1.000.000 đ')).toBeInTheDocument()
  })

  it('lỗi từ máy chủ khi gửi thì giữ hộp mở', async () => {
    svc.createPayment.mockImplementation(() => apiError('Phiếu nhập đã thay đổi'))
    const { onSuccess } = renderPayment()
    const dialog = await paymentDialog()
    await within(dialog).findByLabelText(/^Số tiền trả/)
    await userEvent.click(submitButton(dialog))
    expect(await screen.findByText('Phiếu nhập đã thay đổi')).toBeInTheDocument()
    expect(onSuccess).not.toHaveBeenCalled()
  })
})

describe('trả nợ đầu kỳ', () => {
  const renderOpening = (onSuccess = vi.fn()) => {
    render(
      <ToastProvider>
        <SupplierOpeningPaymentModal open supplier={SUPPLIER} onCancel={vi.fn()} onSuccess={onSuccess} />
      </ToastProvider>
    )
    return { onSuccess }
  }
  const openingDialog = () => screen.findByRole('dialog', { name: 'Trả nợ đầu kỳ' })

  it('gửi đúng payload và báo nợ đầu kỳ còn lại', async () => {
    const { onSuccess } = renderOpening()
    const dialog = await openingDialog()
    const amount = await within(dialog).findByLabelText(/^Số tiền trả/)
    expect(amount).toHaveValue('2.000.000')
    expect(within(dialog).getByText('Nợ đầu kỳ còn lại: 2.000.000 đ')).toBeInTheDocument()
    await retype(amount, '500000')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Xác nhận trả nợ' }))

    await waitFor(() =>
      expect(svc.payOpeningBalance).toHaveBeenCalledWith(5, {
        amount: 500000,
        paymentMethod: 'CASH',
        paymentDate: TODAY,
        note: undefined
      })
    )
    expect(await screen.findByText('Trả nợ đầu kỳ thành công · Còn nợ đầu kỳ 1.500.000 đ')).toBeInTheDocument()
    expect(onSuccess).toHaveBeenCalled()
  })

  it('vượt nợ đầu kỳ thì báo câu lỗi cũ; gõ sai thì khóa nút', async () => {
    renderOpening()
    const dialog = await openingDialog()
    const amount = await within(dialog).findByLabelText(/^Số tiền trả/)
    await retype(amount, '2500000')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Xác nhận trả nợ' }))
    expect(await within(dialog).findByText('Số tiền trả vượt quá nợ đầu kỳ còn lại (2.000.000 đ)')).toBeInTheDocument()

    await retype(amount, 'abc')
    expect(await within(dialog).findByText('Giá trị không hợp lệ')).toBeInTheDocument()
    expect(within(dialog).getByRole('button', { name: 'Xác nhận trả nợ' })).toBeDisabled()
    expect(svc.payOpeningBalance).not.toHaveBeenCalled()
  })
})
