// Test POS và QR chuyển khoản: mock service tra barcode, kho, khách hàng và tạo hóa đơn
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import type { Customer, CustomerPos } from '@/shared/types/customer.type'
import type { InitTransferResponse } from '@/shared/types/invoice.type'
import type { VariantPos } from '@/shared/types/product.type'
import InvoicePosModal from './components/invoice-pos-modal'
import InvoiceTransferModal from './components/invoice-transfer-modal'

const svc = vi.hoisted(() => ({
  getVariantPos: vi.fn(),
  createCash: vi.fn(),
  initTransfer: vi.fn(),
  customerList: vi.fn(),
  getPos: vi.fn()
}))

vi.mock('@/shared/services/product.service', () => ({ default: { getVariantPos: svc.getVariantPos } }))
vi.mock('@/shared/services/invoice.service', () => ({
  default: { createCash: svc.createCash, initTransfer: svc.initTransfer }
}))
vi.mock('@/shared/services/customer.service', () => ({
  default: { getList: svc.customerList, getPos: svc.getPos }
}))
vi.mock('@/shared/hook/useWarehouseOptions', () => {
  const warehouses = [
    { id: 1, name: 'Kho chính', address: null, isDefault: true },
    { id: 2, name: 'Kho phụ', address: null, isDefault: false }
  ]
  return {
    default: () => ({ warehouses, defaultWarehouse: warehouses[0], isLoading: false, loadError: null, reload: vi.fn() })
  }
})

const AO: VariantPos = {
  id: 5,
  sku: 'AO-TRANG-M',
  barcode: '8930001',
  variantName: 'Áo thun trắng M',
  salePrice: 100_000,
  unit: 'cái',
  maxDiscountRate: 20,
  taxRate: 10,
  instock: 12
}

const CUSTOMER: Customer = {
  id: 7,
  code: 'KH-00007',
  name: 'Lê Thị Lan',
  phone: '0911222333',
  email: null,
  address: null,
  customerGroup: 'VIP',
  customerGroupPolicyId: 3,
  point: 10,
  note: 'TEST'
}

const CUSTOMER_POS: CustomerPos = {
  id: 7,
  code: 'KH-00007',
  name: 'Lê Thị Lan',
  phone: '0911222333',
  customerGroup: 'VIP',
  point: 10,
  defaultDiscountRate: 5,
  maxDiscountRate: 20
}

const handlers = () => ({ onCancel: vi.fn(), onCashCreated: vi.fn(), onTransferCreated: vi.fn() })

const renderPos = (h = handlers()) => {
  render(
    <ToastProvider>
      <ConfirmProvider>
        <InvoicePosModal open {...h} />
      </ConfirmProvider>
    </ToastProvider>
  )
  return h
}

const barcodeInput = () => screen.getByRole('textbox', { name: 'Barcode hoặc SKU' })
const footerTotal = () => (screen.getByText('Tổng thanh toán').parentElement as HTMLElement).textContent ?? ''

const scan = async (code = '8930001') => {
  await userEvent.type(barcodeInput(), code + '{Enter}')
  await waitFor(() => expect(barcodeInput()).toHaveValue(''))
}

beforeEach(() => {
  vi.clearAllMocks()
  svc.getVariantPos.mockResolvedValue({ data: { data: AO } })
  svc.customerList.mockResolvedValue({ data: { data: { content: [CUSTOMER], totalElements: 1, totalPages: 1 } } })
  svc.getPos.mockResolvedValue({ data: { data: CUSTOMER_POS } })
})

describe('POS bán hàng', () => {
  it('focuses the barcode field when opened', async () => {
    renderPos()
    expect(screen.getByRole('dialog', { name: 'Bán hàng tại quầy' })).toHaveClass('sb-dialog--xl')
    await waitFor(() => expect(barcodeInput()).toHaveFocus())
  })

  it('adds a line on scan, increments the same line on rescan and refocuses the barcode field', async () => {
    renderPos()
    await scan()
    expect(svc.getVariantPos).toHaveBeenCalledWith('8930001', 1)
    expect(await screen.findByText('Áo thun trắng M')).toBeInTheDocument()
    await waitFor(() => expect(barcodeInput()).toHaveFocus())

    await scan()
    await waitFor(() => expect(screen.getByRole('textbox', { name: 'Số lượng' })).toHaveValue('2'))
    expect(screen.getAllByRole('textbox', { name: 'Số lượng' })).toHaveLength(1)
    await waitFor(() => expect(barcodeInput()).toHaveFocus())
    // 2 × 100.000 + VAT 10% = 220.000
    expect(footerTotal()).toContain('220.000')
  })

  it('warns when quantity exceeds the scanned stock and still allows selling', async () => {
    svc.createCash.mockResolvedValue({ data: { message: 'ok', data: { id: 1 } } })
    renderPos()
    await scan()
    expect(screen.queryByText(/sản phẩm bán vượt tồn kho/)).toBeNull()

    const qty = screen.getByRole('textbox', { name: 'Số lượng' })
    await userEvent.clear(qty)
    await userEvent.type(qty, '13')

    const warningTitle = await screen.findByText('1 sản phẩm bán vượt tồn kho')
    const warning = warningTitle.closest('[role="status"]') as HTMLElement
    expect(within(warning).getByRole('listitem')).toHaveTextContent('Áo thun trắng M: tồn 12 cái')
    expect(qty).toHaveValue('13')
    expect(qty).not.toHaveAttribute('aria-invalid')

    // Cảnh báo chỉ để nhắc, không chặn bán
    const submit = screen.getByRole('button', { name: 'Thu tiền mặt' })
    expect(submit).toBeEnabled()
    await userEvent.click(submit)
    await waitFor(() =>
      expect(svc.createCash).toHaveBeenCalledWith(
        expect.objectContaining({ items: [{ variantId: 5, quantity: 13, discountRate: null }] })
      )
    )
  })

  it('does not warn when quantity equals the scanned stock', async () => {
    renderPos()
    await scan()
    const qty = screen.getByRole('textbox', { name: 'Số lượng' })
    // Cảnh báo đã hiện phải biến mất khi người bán hạ số lượng về đúng tồn kho.
    await userEvent.clear(qty)
    await userEvent.type(qty, '13')
    expect(await screen.findByText('1 sản phẩm bán vượt tồn kho')).toBeInTheDocument()
    await userEvent.clear(qty)
    await userEvent.type(qty, '12')

    expect(qty).toHaveValue('12')
    expect(screen.queryByText(/sản phẩm bán vượt tồn kho/)).toBeNull()
    expect(qty).not.toHaveAttribute('aria-invalid')
  })

  it('keeps the barcode and shows the error when the product is not found', async () => {
    svc.getVariantPos.mockRejectedValueOnce(new Error('404'))
    renderPos()
    await userEvent.type(barcodeInput(), '000{Enter}')
    expect(await screen.findByText('Có lỗi xảy ra. Vui lòng thử lại.')).toBeInTheDocument()
    expect(barcodeInput()).toHaveValue('000')
    await waitFor(() => expect(barcodeInput()).toHaveFocus())
  })

  it('lets the cashier retype a quantity without it jumping back to 1', async () => {
    renderPos()
    await scan()
    await scan()
    const qty = await screen.findByRole('textbox', { name: 'Số lượng' })
    await waitFor(() => expect(qty).toHaveValue('2'))
    await userEvent.clear(qty)
    await userEvent.type(qty, '5')
    await userEvent.tab()
    expect(qty).toHaveValue('5')
    expect(footerTotal()).toContain('550.000')
  })

  it.each(['abc', '0', ''])('falls back to quantity 1 when the quantity is "%s", never NaN', async (typed) => {
    renderPos()
    await scan()
    await scan()
    const qty = await screen.findByRole('textbox', { name: 'Số lượng' })
    await waitFor(() => expect(qty).toHaveValue('2'))
    await userEvent.clear(qty)
    if (typed) await userEvent.type(qty, typed)
    // Đang gõ dở thì tổng vẫn là số hợp lệ
    expect(footerTotal()).not.toContain('NaN')
    await userEvent.tab()
    expect(qty).toHaveValue('1')
    expect(qty).not.toHaveAttribute('aria-invalid')
    const dialog = screen.getByRole('dialog', { name: 'Bán hàng tại quầy' })
    expect(dialog.textContent).not.toContain('NaN')
    // Theo logic cũ: số lượng sai hoặc 0 thì tính là 1 → 110.000
    expect(footerTotal()).toContain('110.000')
  })

  it('a line already at quantity 1 also clears the invalid text on blur', async () => {
    renderPos()
    await scan()
    const qty = await screen.findByRole('textbox', { name: 'Số lượng' })
    await userEvent.clear(qty)
    await userEvent.type(qty, 'abc')
    await userEvent.tab()
    expect(qty).toHaveValue('1')
    expect(footerTotal()).toContain('110.000')
  })

  it('caps a typed discount at the product limit, like the old field did', async () => {
    renderPos()
    await scan()
    const discount = await screen.findByRole('textbox', { name: 'Chiết khấu phần trăm' })
    await userEvent.type(discount, '60')
    await userEvent.tab()
    // Trần 20%: 100.000 − 20% = 80.000, cộng VAT 10% = 88.000
    await waitFor(() => expect(discount).toHaveValue('20'))
    expect(discount).not.toHaveAttribute('aria-invalid')
    expect(footerTotal()).toContain('88.000')
  })

  it('reads a typed "7.5" discount as 7,5%', async () => {
    renderPos()
    await scan()
    const discount = await screen.findByRole('textbox', { name: 'Chiết khấu phần trăm' })
    await userEvent.type(discount, '7.5')
    // 100.000 − 7,5% = 92.500; VAT 10% = 9.250 → 101.750
    expect(footerTotal()).toContain('101.750')
    await userEvent.tab()
    expect(discount).toHaveValue('7,5')
    expect(footerTotal()).toContain('101.750')
  })

  it('keeps the last valid discount while the text is half-typed or invalid, and locks the main button', async () => {
    svc.createCash.mockResolvedValue({ data: { message: 'ok', data: { id: 1 } } })
    renderPos()
    await scan()
    const discount = await screen.findByRole('textbox', { name: 'Chiết khấu phần trăm' })
    await userEvent.type(discount, '10')
    await userEvent.tab()
    // 100.000 − 10% = 90.000; VAT 10% → 99.000
    expect(footerTotal()).toContain('99.000')

    await userEvent.clear(discount)
    await userEvent.type(discount, 'abc')
    // Gõ dở / gõ sai: không về chiết khấu mặc định (0% → 110.000)
    expect(footerTotal()).toContain('99.000')
    await userEvent.tab()
    expect(footerTotal()).toContain('99.000')
    expect(discount).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByText(/Giá trị không hợp lệ/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Thu tiền mặt' })).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'Chuyển khoản QR' }))
    expect(screen.getByRole('button', { name: 'Tạo QR chuyển khoản' })).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'Tiền mặt' }))

    await userEvent.clear(discount)
    await userEvent.type(discount, '12')
    await userEvent.tab()
    expect(screen.queryByText(/Giá trị không hợp lệ/)).toBeNull()
    const submit = screen.getByRole('button', { name: 'Thu tiền mặt' })
    expect(submit).toBeEnabled()
    await userEvent.click(submit)
    await waitFor(() =>
      expect(svc.createCash).toHaveBeenCalledWith(
        expect.objectContaining({ items: [{ variantId: 5, quantity: 1, discountRate: 12 }] })
      )
    )
  })

  it('an emptied discount field returns the line to the default discount', async () => {
    svc.createCash.mockResolvedValue({ data: { message: 'ok', data: { id: 1 } } })
    renderPos()
    await scan()
    const discount = await screen.findByRole('textbox', { name: 'Chiết khấu phần trăm' })
    await userEvent.type(discount, '10')
    await userEvent.tab()
    expect(footerTotal()).toContain('99.000')
    await userEvent.clear(discount)
    await userEvent.tab()
    expect(footerTotal()).toContain('110.000')
    await userEvent.click(screen.getByRole('button', { name: 'Thu tiền mặt' }))
    await waitFor(() =>
      expect(svc.createCash).toHaveBeenCalledWith(
        expect.objectContaining({ items: [{ variantId: 5, quantity: 1, discountRate: null }] })
      )
    )
  })

  it('gives the cart compact fixed columns so the table fits the xl dialog without scrolling', async () => {
    renderPos()
    await scan()
    const widthOf = (name: string) => Number.parseFloat(screen.getByRole('columnheader', { name }).style.width)
    expect(widthOf('SL')).toBe(88)
    // Brief: khoảng 96 px; 104 px để "12,25 %" không bị cắt (đo trên Chromium)
    expect(widthOf('CK (%)')).toBe(104)
    // Cột trái của POS ở cỡ xl: 1120 − 2×22 (lề thân) − 16 (khe) − 340 (cột phải) − 2 (viền thẻ) = 718 px.
    // Các cột cố định cộng với chỗ tối thiểu ~200 px cho tên sản phẩm phải vừa, kể cả nút bỏ dòng (~56 px với lề ô)
    const fixed = ['Đơn giá', 'SL', 'CK (%)', 'Thành tiền'].reduce((sum, name) => sum + widthOf(name), 0)
    expect(fixed + 56 + 200).toBeLessThanOrEqual(718)
  })

  it('shows the capped discount again when the cashier retypes above the cap', async () => {
    renderPos()
    await scan()
    const discount = await screen.findByRole('textbox', { name: 'Chiết khấu phần trăm' })
    await userEvent.type(discount, '60')
    await userEvent.tab()
    await waitFor(() => expect(discount).toHaveValue('20'))
    // Dòng đã ở trần 20%: gõ vượt trần lần nữa thì ô phải hiện lại 20, khớp với số tiền đang tính
    // Gõ thêm "0" vào cuối "20" → "200": giá trị bị hạ về 20 (không đổi) nên ô không tự cập nhật
    await userEvent.type(discount, '0')
    await userEvent.tab()
    await waitFor(() => expect(discount).toHaveValue('20'))
    expect(footerTotal()).toContain('88.000')
  })

  it('disables the main button while the cart is empty', async () => {
    renderPos()
    expect(screen.getByRole('button', { name: 'Thu tiền mặt' })).toBeDisabled()
    await scan()
    await waitFor(() => expect(screen.getByRole('button', { name: 'Thu tiền mặt' })).toBeEnabled())
  })

  it('switches the main button label with the payment method', async () => {
    renderPos()
    await userEvent.click(screen.getByRole('button', { name: 'Chuyển khoản QR' }))
    expect(screen.getByRole('button', { name: 'Chuyển khoản QR' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: 'Tạo QR chuyển khoản' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Thu tiền mặt' })).toBeNull()
    await userEvent.click(screen.getByRole('button', { name: 'Tiền mặt' }))
    expect(screen.getByRole('button', { name: 'Thu tiền mặt' })).toBeInTheDocument()
  })

  it('sends a cash sale once even when the button is double-clicked', async () => {
    let finish!: (value: unknown) => void
    svc.createCash.mockReturnValue(new Promise((resolve) => (finish = resolve)))
    const h = renderPos()
    await scan()
    const submit = await screen.findByRole('button', { name: 'Thu tiền mặt' })
    await waitFor(() => expect(submit).toBeEnabled())
    await userEvent.dblClick(submit)
    expect(svc.createCash).toHaveBeenCalledTimes(1)
    expect(svc.createCash).toHaveBeenCalledWith({
      customerId: null,
      warehouseId: 1,
      items: [{ variantId: 5, quantity: 1, discountRate: null }]
    })
    finish({ data: { message: 'Đã tạo hóa đơn', data: { id: 99 } } })
    await waitFor(() => expect(h.onCashCreated).toHaveBeenCalledWith({ id: 99 }))
  })

  it('creates a transfer QR with the chosen warehouse', async () => {
    const info = { invoiceId: 99 }
    svc.initTransfer.mockResolvedValue({ data: { message: 'Đã tạo QR', data: info } })
    const h = renderPos()
    await scan()
    await userEvent.selectOptions(screen.getByLabelText('Kho bán'), '2')
    await userEvent.click(screen.getByRole('button', { name: 'Chuyển khoản QR' }))
    await userEvent.click(screen.getByRole('button', { name: 'Tạo QR chuyển khoản' }))
    await waitFor(() => expect(h.onTransferCreated).toHaveBeenCalledWith(info))
    expect(svc.initTransfer).toHaveBeenCalledWith(expect.objectContaining({ warehouseId: 2 }))
    expect(svc.createCash).not.toHaveBeenCalled()
  })

  it('picks a customer through server search and applies their default discount', async () => {
    svc.createCash.mockResolvedValue({ data: { message: 'ok', data: { id: 1 } } })
    renderPos()
    await scan()
    const box = screen.getByRole('combobox', { name: 'Khách hàng' })
    await userEvent.type(box, 'Lan')
    await waitFor(() => expect(svc.customerList).toHaveBeenCalledWith(0, 20, 'Lan'))
    await userEvent.click(await screen.findByRole('option', { name: 'Lê Thị Lan · 0911222333' }))
    await waitFor(() => expect(svc.getPos).toHaveBeenCalledWith('0911222333'))
    expect(await screen.findByText('Khách VIP')).toBeInTheDocument()
    // 100.000 − 5% = 95.000; VAT 10% = 9.500 → 104.500
    await waitFor(() => expect(footerTotal()).toContain('104.500'))
    await userEvent.click(screen.getByRole('button', { name: 'Thu tiền mặt' }))
    await waitFor(() => expect(svc.createCash).toHaveBeenCalledWith(expect.objectContaining({ customerId: 7 })))
  })

  it('clears the chosen customer with "Bỏ chọn"', async () => {
    renderPos()
    await userEvent.type(screen.getByRole('combobox', { name: 'Khách hàng' }), 'Lan')
    await userEvent.click(await screen.findByRole('option', { name: 'Lê Thị Lan · 0911222333' }))
    expect(await screen.findByText('Khách VIP')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Bỏ chọn' }))
    expect(screen.queryByText('Khách VIP')).toBeNull()
    expect(screen.getByRole('combobox', { name: 'Khách hàng' })).toHaveValue('')
  })

  it('"Đóng" closes the POS', async () => {
    const h = renderPos()
    const dialog = screen.getByRole('dialog', { name: 'Bán hàng tại quầy' })
    const closeButtons = within(dialog).getAllByRole('button', { name: 'Đóng' })
    await userEvent.click(closeButtons[closeButtons.length - 1])
    expect(h.onCancel).toHaveBeenCalled()
  })
})

describe('QR chuyển khoản', () => {
  const INFO: InitTransferResponse = {
    invoiceId: 12,
    invoiceCode: 'HD-000012',
    qrPayload: '00020101021238570010A000000727',
    amount: 550_000,
    totalAmount: 550_000,
    description: 'Thanh toan HD-000012',
    expiresAt: new Date(Date.now() + 9 * 60 * 1000).toISOString()
  }

  const renderTransfer = (info: InitTransferResponse = INFO) => {
    const h = { onClose: vi.fn(), onConfirm: vi.fn(), onCancel: vi.fn() }
    render(
      <ToastProvider>
        <InvoiceTransferModal info={info} loadingInvoiceId={null} {...h} />
      </ToastProvider>
    )
    return h
  }

  it('shows the QR, the amount and the transfer content', () => {
    renderTransfer()
    const dialog = screen.getByRole('dialog', { name: 'Chờ khách chuyển khoản' })
    expect(within(dialog).getByRole('img', { name: 'QR chuyển khoản hóa đơn HD-000012' })).toHaveAttribute(
      'src',
      expect.stringContaining(encodeURIComponent(INFO.qrPayload))
    )
    expect(within(dialog).getByText('HD-000012')).toHaveClass('sb-mono')
    expect(within(dialog).getByText('Thanh toan HD-000012')).toBeInTheDocument()
    expect(within(dialog).getByText(/Mã QR còn hiệu lực 0[89]:\d\d/)).toBeInTheDocument()
  })

  it('warns when the QR has expired', () => {
    renderTransfer({ ...INFO, expiresAt: new Date(Date.now() - 1000).toISOString() })
    expect(screen.getByText('QR đã hết hạn')).toBeInTheDocument()
  })

  it('passes the invoice id to confirm and cancel', async () => {
    const h = renderTransfer()
    await userEvent.click(screen.getByRole('button', { name: 'Xác nhận đã nhận tiền' }))
    expect(h.onConfirm).toHaveBeenCalledWith(12)
    await userEvent.click(screen.getByRole('button', { name: 'Hủy hóa đơn' }))
    expect(h.onCancel).toHaveBeenCalledWith(12)
  })
})
