// Test modal lập/sửa phiếu nhập: mock service nhà cung cấp, sản phẩm, VAT; kiểm tra dòng hàng, tổng tiền và chặn lưu khi ô số sai
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import type { ProductDetail, ProductSummary } from '@/shared/types/product.type'
import type { PurchaseOrderDetail } from '@/shared/types/purchase-order.type'
import type { Supplier } from '@/shared/types/supplier.type'
import type { TaxCategory } from '@/shared/types/tax-category.type'
import PurchaseOrderCreateModal from './components/purchase-order-create-modal'

const svc = vi.hoisted(() => ({
  supplierList: vi.fn(),
  productList: vi.fn(),
  productDetail: vi.fn(),
  taxList: vi.fn(),
  warehouseList: vi.fn()
}))

vi.mock('@/shared/services/supplier.service', () => ({ default: { getList: svc.supplierList } }))
vi.mock('@/shared/services/product.service', () => ({
  default: { getList: svc.productList, getDetail: svc.productDetail }
}))
vi.mock('@/shared/services/tax-category.service', () => ({ default: { getList: svc.taxList } }))
vi.mock('@/shared/services/warehouse.service', () => ({ default: { getList: svc.warehouseList } }))

const page = <T,>(content: T[]) => ({ data: { data: { content, totalElements: content.length, totalPages: 1 } } })

const SUPPLIER: Supplier = {
  id: 3,
  code: 'NCC-003',
  name: 'Công ty May Việt',
  taxCode: '0101234567',
  phone: '0900000003',
  email: 'mayviet@example.com',
  address: 'Hà Nội',
  contactPerson: 'Chị Hoa',
  paymentTerm: 'NET_30' as Supplier['paymentTerm'],
  openingBalance: 0,
  status: 'ACTIVE' as Supplier['status'],
  debt: 0
}

const PRODUCT: ProductSummary = { productId: 21, name: 'Áo thun', unit: 'cái' }

const PRODUCT_DETAIL = {
  productSumary: PRODUCT,
  productVariantSumaries: [
    {
      productVariantId: 101,
      sku: 'AO-M',
      barcode: '893001',
      variantName: 'Áo thun M',
      unit: 'cái',
      attributes: {},
      costPrice: 50_000,
      salePrice: 90_000,
      minimumStock: 0,
      stockQuantity: 10
    },
    {
      productVariantId: 102,
      sku: 'AO-L',
      barcode: '893002',
      variantName: 'Áo thun L',
      unit: 'cái',
      attributes: {},
      costPrice: 55_000,
      salePrice: 95_000,
      minimumStock: 0,
      stockQuantity: 4
    }
  ],
  images: []
} as unknown as ProductDetail

const TAXES: TaxCategory[] = [
  { id: 1, name: 'Không chịu thuế', rate: 0, effectiveFrom: '2024-01-01', effectiveTo: null, description: null },
  { id: 2, name: 'VAT 10', rate: 10, effectiveFrom: '2024-01-01', effectiveTo: null, description: null }
]

const WAREHOUSES = [
  { id: 1, name: 'Kho chính', address: 'Hà Nội', isDefault: true },
  { id: 2, name: 'Kho phụ', address: 'Hải Phòng', isDefault: false }
]

const EDIT_ORDER: PurchaseOrderDetail = {
  id: 9,
  code: 'PN-000009',
  supplierName: 'Công ty May Việt',
  warehouseName: 'Kho chính',
  supplierInvoiceNo: 'HD-77',
  date: '2026-10-20',
  dueDate: null,
  status: 'DRAFT',
  subtotal: 200_000,
  taxAmount: 20_000,
  totalAmount: 220_000,
  note: 'Hàng thu đông',
  items: [
    {
      variantId: 101,
      sku: 'AO-M',
      productName: 'Áo thun',
      variantName: 'Áo thun M',
      quantity: 4,
      unit: 'cái',
      unitCost: 50_000,
      taxRate: 10,
      taxAmount: 20_000,
      lineTotal: 220_000
    }
  ]
}

const renderModal = (props: Partial<Parameters<typeof PurchaseOrderCreateModal>[0]> = {}) => {
  const onSubmit = vi.fn().mockResolvedValue(true)
  const onCancel = vi.fn()
  render(
    <ToastProvider>
      <ConfirmProvider>
        <PurchaseOrderCreateModal open onCancel={onCancel} onSubmit={onSubmit} {...props} />
      </ConfirmProvider>
    </ToastProvider>
  )
  return { onSubmit: (props.onSubmit as typeof onSubmit) ?? onSubmit, onCancel }
}

const dialog = () => screen.getByRole('dialog')
const qtyInputs = () => screen.getAllByRole('textbox', { name: 'Số lượng' })
const costInputs = () => screen.getAllByRole('textbox', { name: 'Đơn giá nhập' })
const summaryText = () => (screen.getByText('Tiền hàng').closest('.sb-txsum') as HTMLElement).textContent ?? ''
const submitButton = () => screen.getByRole('button', { name: 'Tạo phiếu nhập' })
const warehouseSelect = () => screen.getByRole('combobox', { name: 'Kho nhập' })

const pickOption = async (combobox: HTMLElement, optionName: string) => {
  await userEvent.click(combobox)
  await userEvent.click(await screen.findByRole('option', { name: optionName }))
}

const pickSupplier = () =>
  pickOption(screen.getByRole('combobox', { name: 'Nhà cung cấp' }), 'Công ty May Việt · NCC-003')

const fillRow = async (index: number, variantName: string, quantity: string) => {
  await pickOption(screen.getAllByRole('combobox', { name: 'Sản phẩm' })[index], 'Áo thun · cái')
  const variant = screen.getAllByRole('combobox', { name: 'Biến thể' })[index]
  await waitFor(() => expect(variant).toBeEnabled())
  await pickOption(variant, variantName)
  await userEvent.type(qtyInputs()[index], quantity)
  await userEvent.tab()
}

beforeEach(() => {
  vi.clearAllMocks()
  svc.supplierList.mockResolvedValue(page([SUPPLIER]))
  svc.productList.mockResolvedValue(page([PRODUCT]))
  svc.productDetail.mockResolvedValue({ data: { data: PRODUCT_DETAIL } })
  svc.taxList.mockResolvedValue(page(TAXES))
  svc.warehouseList.mockResolvedValue({ data: { data: WAREHOUSES } })
})

describe('Lập phiếu nhập', () => {
  it('opens as an xl dialog with the old title', async () => {
    renderModal()
    expect(screen.getByRole('dialog', { name: 'Lập phiếu nhập hàng' })).toHaveClass('sb-dialog--xl')
    await waitFor(() => expect(svc.taxList).toHaveBeenCalledWith(0, 50))
  })

  it('requires a supplier before saving', async () => {
    const { onSubmit } = renderModal()
    await fillRow(0, 'Áo thun M · AO-M', '2')
    await userEvent.click(submitButton())
    expect(await screen.findByText('Vui lòng chọn nhà cung cấp trước khi lưu phiếu nhập')).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('requires at least one product line', async () => {
    const { onSubmit } = renderModal()
    await pickSupplier()
    await userEvent.click(submitButton())
    expect(await screen.findByText('Phiếu nhập phải có ít nhất một sản phẩm')).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('fills the unit cost from the variant cost price and computes totals with VAT', async () => {
    renderModal()
    await fillRow(0, 'Áo thun M · AO-M', '3')
    expect(costInputs()[0]).toHaveValue('50.000')

    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'VAT' }), 'VAT 10 (10%)')
    // 3 × 50.000 = 150.000; VAT 10% = 15.000; tổng 165.000
    await waitFor(() => expect(summaryText()).toContain('165.000'))
    expect(summaryText()).toContain('150.000')
    expect(summaryText()).toContain('15.000')
    expect(within(dialog()).getByText('1 dòng hàng · 3 sản phẩm')).toBeInTheDocument()
  })

  it('keeps the same variant added twice as two separate lines, like the old form', async () => {
    const { onSubmit } = renderModal()
    await waitFor(() => expect(warehouseSelect()).toHaveValue('1'))
    await pickSupplier()
    await fillRow(0, 'Áo thun M · AO-M', '2')
    await userEvent.click(screen.getByRole('button', { name: 'Thêm dòng' }))
    await fillRow(1, 'Áo thun M · AO-M', '3')

    expect(qtyInputs()).toHaveLength(2)
    // (2 + 3) × 50.000, VAT 0%
    expect(summaryText()).toContain('250.000')
    expect(within(dialog()).getByText('2 dòng hàng · 5 sản phẩm')).toBeInTheDocument()

    await userEvent.click(submitButton())
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1))
    expect(onSubmit.mock.calls[0][0]).toEqual({
      warehouseId: 1,
      supplierId: 3,
      date: expect.stringMatching(/^\d{4}-\d{2}-\d{2}$/),
      supplierInvoiceNo: undefined,
      note: undefined,
      draft: false,
      items: [
        { variantId: 101, quantity: 2, unitCost: 50_000, taxCategoryId: 1 },
        { variantId: 101, quantity: 3, unitCost: 50_000, taxCategoryId: 1 }
      ]
    })
  })

  it('defaults to the default warehouse and sends the warehouse the user picks', async () => {
    const { onSubmit } = renderModal()
    await waitFor(() => expect(warehouseSelect()).toBeEnabled())
    expect(warehouseSelect()).toHaveValue('1')

    await userEvent.selectOptions(warehouseSelect(), '2')
    await pickSupplier()
    await fillRow(0, 'Áo thun M · AO-M', '2')
    await userEvent.click(submitButton())

    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1))
    expect(onSubmit.mock.calls[0][0]).toMatchObject({ warehouseId: 2 })
  })

  it('sends draft=true and changes the main button when "Lưu nháp" is on', async () => {
    const { onSubmit } = renderModal()
    await pickSupplier()
    await fillRow(0, 'Áo thun L · AO-L', '1')
    await userEvent.click(screen.getByRole('switch', { name: 'Lưu nháp' }))
    await userEvent.click(screen.getByRole('button', { name: 'Lưu nháp' }))
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1))
    expect(onSubmit.mock.calls[0][0]).toMatchObject({
      draft: true,
      items: [{ variantId: 102, quantity: 1, unitCost: 55_000, taxCategoryId: 1 }]
    })
  })

  it.each(['abc', '-2'])('blocks saving and never shows NaN when the quantity is "%s"', async (typed) => {
    const { onSubmit } = renderModal()
    await pickSupplier()
    await fillRow(0, 'Áo thun M · AO-M', '2')
    const qty = qtyInputs()[0]
    await userEvent.clear(qty)
    await userEvent.type(qty, typed)
    expect(dialog().textContent).not.toContain('NaN')
    await userEvent.tab()

    expect(qty).toHaveAttribute('aria-invalid', 'true')
    expect(await within(dialog()).findByText(/Số lượng dòng 1:/)).toBeInTheDocument()
    expect(submitButton()).toBeDisabled()
    expect(dialog().textContent).not.toContain('NaN')
    await userEvent.click(submitButton())
    expect(onSubmit).not.toHaveBeenCalled()

    // Sửa lại cho đúng thì mở khóa và gửi được
    await userEvent.clear(qty)
    await userEvent.type(qty, '4')
    await userEvent.tab()
    expect(submitButton()).toBeEnabled()
    await userEvent.click(submitButton())
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1))
    expect(onSubmit.mock.calls[0][0].items).toEqual([
      { variantId: 101, quantity: 4, unitCost: 50_000, taxCategoryId: 1 }
    ])
  })

  it('reads a decimal quantity typed with a comma', async () => {
    const { onSubmit } = renderModal()
    await pickSupplier()
    await fillRow(0, 'Áo thun M · AO-M', '1,5')
    expect(summaryText()).toContain('75.000')
    await userEvent.click(submitButton())
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1))
    expect(onSubmit.mock.calls[0][0].items[0].quantity).toBe(1.5)
  })

  it('blocks saving when the unit cost is invalid', async () => {
    const { onSubmit } = renderModal()
    await pickSupplier()
    await fillRow(0, 'Áo thun M · AO-M', '2')
    const cost = costInputs()[0]
    await userEvent.clear(cost)
    await userEvent.type(cost, '12abc')
    await userEvent.tab()
    expect(await within(dialog()).findByText(/Đơn giá nhập dòng 1:/)).toBeInTheDocument()
    expect(submitButton()).toBeDisabled()
    expect(dialog().textContent).not.toContain('NaN')
    await userEvent.click(submitButton())
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it.each(['32/13/2026', '01/01/2999'])(
    'blocks saving when the import date "%s" is invalid or in the future',
    async (typed) => {
      const { onSubmit } = renderModal()
      await pickSupplier()
      await fillRow(0, 'Áo thun M · AO-M', '2')
      const dateInput = screen.getByRole('textbox', { name: 'Ngày nhập' })
      await userEvent.clear(dateInput)
      await userEvent.type(dateInput, typed)
      await userEvent.tab()
      expect(await screen.findByText('Ngày nhập không hợp lệ hoặc là ngày trong tương lai')).toBeInTheDocument()
      expect(submitButton()).toBeDisabled()
      await userEvent.click(submitButton())
      expect(onSubmit).not.toHaveBeenCalled()

      // Xóa trắng ô thì như khi xóa ngày ở bản cũ: không gửi ngày
      await userEvent.clear(dateInput)
      await userEvent.tab()
      expect(submitButton()).toBeEnabled()
      await userEvent.click(submitButton())
      await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1))
      expect(onSubmit.mock.calls[0][0].date).toBeUndefined()
    }
  )

  it('clears the line error when the invalid line is removed', async () => {
    renderModal()
    await pickSupplier()
    await fillRow(0, 'Áo thun M · AO-M', '2')
    await userEvent.click(screen.getByRole('button', { name: 'Thêm dòng' }))
    await userEvent.type(qtyInputs()[1], 'x')
    await userEvent.tab()
    expect(await within(dialog()).findByText(/Số lượng dòng 2:/)).toBeInTheDocument()
    expect(submitButton()).toBeDisabled()

    await userEvent.click(screen.getAllByRole('button', { name: 'Xóa dòng hàng' })[1])
    expect(qtyInputs()).toHaveLength(1)
    expect(within(dialog()).queryByText(/Số lượng dòng/)).not.toBeInTheDocument()
    expect(submitButton()).toBeEnabled()
  })

  it('asks for every field of a started line', async () => {
    const { onSubmit } = renderModal()
    await pickSupplier()
    await pickOption(screen.getAllByRole('combobox', { name: 'Sản phẩm' })[0], 'Áo thun · cái')
    await userEvent.click(submitButton())
    expect(
      await screen.findByText(
        'Vui lòng chọn đủ biến thể, số lượng lớn hơn 0, đơn giá nhập và mức VAT cho từng dòng hàng'
      )
    ).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('closes after a successful save', async () => {
    const { onCancel } = renderModal()
    await pickSupplier()
    await fillRow(0, 'Áo thun M · AO-M', '2')
    await userEvent.click(submitButton())
    await waitFor(() => expect(onCancel).toHaveBeenCalledTimes(1))
  })
})

describe('Sửa phiếu nháp', () => {
  it('loads the draft lines and matches the VAT by rate', async () => {
    const { onSubmit } = renderModal({ editOrder: EDIT_ORDER })
    expect(screen.getByRole('dialog', { name: 'Cập nhật phiếu nhập' })).toBeInTheDocument()
    expect(within(dialog()).getByText('AO-M')).toBeInTheDocument()
    expect(within(dialog()).getByText('Áo thun M')).toBeInTheDocument()
    expect(within(dialog()).queryByText('Giữ nguyên')).not.toBeInTheDocument()
    expect(qtyInputs()[0]).toHaveValue('4')
    await waitFor(() => expect(screen.getByRole('combobox', { name: 'VAT' })).toHaveValue('2'))
    // Phiếu đang sửa khớp lại đúng kho hiện tại theo tên
    await waitFor(() => expect(warehouseSelect()).toHaveValue('1'))
    // 4 × 50.000 + VAT 10%
    expect(summaryText()).toContain('220.000')

    await userEvent.click(screen.getByRole('button', { name: 'Lưu thay đổi' }))
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1))
    expect(onSubmit.mock.calls[0][0]).toEqual({
      warehouseId: 1,
      supplierId: undefined,
      date: '2026-10-20',
      supplierInvoiceNo: 'HD-77',
      note: 'Hàng thu đông',
      items: [{ variantId: 101, quantity: 4, unitCost: 50_000, taxCategoryId: 2 }]
    })
  })
})
