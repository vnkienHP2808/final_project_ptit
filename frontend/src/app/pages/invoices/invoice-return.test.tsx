// Test modal trả hàng: mock API hàng có thể trả và tạo phiếu, bọc ToastProvider + ConfirmProvider
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import type { InvoiceDetail, ReturnableInvoice } from '@/shared/types/invoice.type'
import InvoiceReturnModal from './components/invoice-return-modal'

const svc = vi.hoisted(() => ({
  getReturnable: vi.fn(),
  createReturn: vi.fn()
}))

vi.mock('@/shared/services/invoice.service', () => ({
  default: { getReturnable: svc.getReturnable, createReturn: svc.createReturn }
}))

const RETURNED_ITEM = {
  invoiceItemId: 102,
  variantId: 6,
  sku: 'QUAN-DEN-L',
  variantName: 'Quần đen L',
  unitName: 'cái',
  unitPrice: 200_000,
  discountRate: 0,
  taxRate: 10,
  soldQuantity: 2,
  returnedQuantity: 2,
  returnableQuantity: 0,
  maxRefundAmount: 0
}

const RETURNABLE: ReturnableInvoice = {
  invoiceId: 11,
  code: 'HD-000011',
  customerId: 7,
  customerName: 'Nguyễn Văn An',
  warehouseId: 1,
  warehouseName: 'Kho chính',
  items: [
    {
      invoiceItemId: 101,
      variantId: 5,
      sku: 'AO-TRANG-M',
      variantName: 'Áo thun trắng M',
      unitName: 'cái',
      unitPrice: 100_000,
      discountRate: 10,
      taxRate: 10,
      soldQuantity: 5,
      returnedQuantity: 1,
      returnableQuantity: 4,
      maxRefundAmount: 396_000
    },
    RETURNED_ITEM
  ]
}

const CREATED: InvoiceDetail = {
  id: 99,
  code: 'TH-000099',
  type: 'RETURN',
  customerName: 'Nguyễn Văn An',
  customerPhone: '0900000001',
  warehouseName: 'Kho chính',
  subtotal: 200_000,
  discountAmount: 20_000,
  taxAmount: 18_000,
  totalAmount: 198_000,
  paymentMethod: null,
  status: 'COMPLETED',
  createdAt: '2026-11-13T08:00:00',
  createdByName: 'Thu ngân',
  earnedPoints: 0,
  originalInvoiceId: 11,
  originalInvoiceCode: 'HD-000011',
  returnReason: 'Khách đổi size',
  items: [
    {
      id: 201,
      originalInvoiceItemId: 101,
      variantId: 5,
      sku: 'AO-TRANG-M',
      variantName: 'Áo thun trắng M',
      quantity: 2,
      unitPrice: 100_000,
      discountRate: 10,
      discountAmount: 20_000,
      taxRate: 10,
      taxAmount: 18_000,
      lineTotal: 198_000
    }
  ],
  stockWarnings: []
}

const renderModal = () => {
  const handlers = { onCancel: vi.fn(), onCreated: vi.fn() }
  render(
    <ToastProvider>
      <ConfirmProvider>
        <InvoiceReturnModal source={{ id: 11, code: 'HD-000011' }} {...handlers} />
      </ConfirmProvider>
    </ToastProvider>
  )
  return handlers
}

const quantityInput = () => screen.getByRole('textbox', { name: 'Số lượng trả AO-TRANG-M' })

beforeEach(() => {
  vi.clearAllMocks()
  svc.getReturnable.mockResolvedValue({ data: { data: RETURNABLE } })
})

describe('modal trả hàng', () => {
  it('loads the returnable lines for the original invoice', async () => {
    renderModal()
    expect(await screen.findByText('Áo thun trắng M')).toBeInTheDocument()
    expect(svc.getReturnable).toHaveBeenCalledWith(11)
    expect(screen.getByText('Quần đen L')).toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: 'Số lượng trả QUAN-DEN-L' })).toBeDisabled()
  })

  it('caps the return quantity at the remaining amount', async () => {
    renderModal()
    await screen.findByText('Áo thun trắng M')

    const input = quantityInput()
    await userEvent.clear(input)
    await userEvent.type(input, '6')
    await waitFor(() => expect(input).toHaveValue('4'))

    // 4 × 100.000 − CK 10% + VAT 10% = 396.000
    expect(screen.getByRole('dialog').textContent).toContain('396.000')
  })

  it('creates a return with the chosen quantity and reason', async () => {
    svc.createReturn.mockResolvedValue({ data: { message: 'Tạo phiếu trả hàng thành công', data: CREATED } })
    const h = renderModal()
    await screen.findByText('Áo thun trắng M')

    const input = quantityInput()
    await userEvent.clear(input)
    await userEvent.type(input, '2')
    await userEvent.type(screen.getByLabelText('Lý do trả hàng'), 'Khách đổi size')

    await userEvent.click(screen.getByRole('button', { name: 'Tạo phiếu trả hàng' }))
    const dialog = await screen.findByRole('dialog', { name: 'Xác nhận lập phiếu trả hàng?' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo phiếu trả hàng' }))

    await waitFor(() =>
      expect(svc.createReturn).toHaveBeenCalledWith({
        originalInvoiceId: 11,
        reason: 'Khách đổi size',
        items: [{ invoiceItemId: 101, quantity: 2 }]
      })
    )
    expect(h.onCreated).toHaveBeenCalledWith(CREATED)
  })

  it('shows an empty state when every line has already been returned', async () => {
    svc.getReturnable.mockResolvedValue({
      data: { data: { ...RETURNABLE, items: [RETURNED_ITEM] } }
    })
    renderModal()
    expect(await screen.findByText('Hóa đơn đã được trả hết')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Tạo phiếu trả hàng' })).toBeNull()
  })

  it('shows the load error with a retry button', async () => {
    svc.getReturnable.mockRejectedValueOnce(new Error('Lỗi mạng'))
    renderModal()
    expect(await screen.findByText('Không tải được thông tin trả hàng')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Thử lại' }))
    expect(await screen.findByText('Áo thun trắng M')).toBeInTheDocument()
  })
})
