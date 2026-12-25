import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ToastProvider } from '@/shared/design-system'
import type { Category } from '@/shared/types/category.type'
import type { CreateProductRequest, ProductDetail, UpdateProductRequest } from '@/shared/types/product.type'
import CategoryFormModal from './components/category-form-modal'
import ProductFormModal from './components/product-form-modal'
import { TAX_CHECK_DEBOUNCE_MS } from './hooks/use-tax-check'

vi.mock('@/shared/services/tax-category.service', () => ({
  default: {
    getList: () =>
      Promise.resolve({
        data: {
          data: {
            content: [
              {
                id: 7,
                name: 'Không chịu thuế',
                rate: 0,
                effectiveFrom: '2026-01-01',
                effectiveTo: null,
                description: null
              },
              { id: 8, name: 'VAT 8%', rate: 8, effectiveFrom: '2026-01-01', effectiveTo: null, description: null }
            ]
          }
        }
      })
  }
}))
const createCategory = vi.fn()
const taxCheck = vi.fn()
vi.mock('@/shared/services/tax-alert.service', () => ({ default: { check: (p: unknown) => taxCheck(p) } }))
vi.mock('@/shared/services/category.service', () => ({ default: { create: (p: unknown) => createCategory(p) } }))

const categories: Category[] = [
  { id: 3, name: 'Đồ uống', maxDiscountRate: 10, productCount: 4, createdAt: '', updatedAt: '' },
  { id: 4, name: 'Bánh kẹo', maxDiscountRate: null, productCount: 0, createdAt: '', updatedAt: '' }
]

type Submission = { payload: CreateProductRequest | UpdateProductRequest; images: File[] }

const renderForm = (
  product: ProductDetail | null = null,
  onSubmit = vi.fn(() => Promise.resolve(true)),
  canCheckTax = false
) => {
  const onCancel = vi.fn()
  const onCategoryCreated = vi.fn()
  render(
    <ToastProvider>
      <ProductFormModal
        open
        product={product}
        categories={categories}
        isCategoryLoading={false}
        onCancel={onCancel}
        onSubmit={onSubmit}
        onCategoryCreated={onCategoryCreated}
        canCheckTax={canCheckTax}
      />
    </ToastProvider>
  )
  return { onSubmit, onCancel, onCategoryCreated }
}

const lastSubmission = (onSubmit: ReturnType<typeof vi.fn>) =>
  onSubmit.mock.calls[onSubmit.mock.calls.length - 1]?.[0] as Submission

// Ô thuế mặc định được chọn sau khi tải danh mục VAT
const waitForTax = () => waitFor(() => expect(screen.getByLabelText(/^Mức VAT/)).toHaveValue('7'))

const fillVariant = async (
  row: number,
  v: { sku?: string; barcode?: string; name?: string; cost?: string; sale?: string }
) => {
  if (v.sku) await userEvent.type(screen.getByLabelText(`SKU dòng ${row}`), v.sku)
  if (v.barcode) await userEvent.type(screen.getByLabelText(`Mã vạch dòng ${row}`), v.barcode)
  if (v.name) await userEvent.type(screen.getByLabelText(`Tên biến thể dòng ${row}`), v.name)
  if (v.cost) await userEvent.type(screen.getByLabelText(`Giá vốn dòng ${row}`), v.cost)
  if (v.sale) await userEvent.type(screen.getByLabelText(`Giá bán dòng ${row}`), v.sale)
}

const fillGeneral = async () => {
  await userEvent.type(screen.getByLabelText(/^Tên sản phẩm/), 'Nước suối')
  await userEvent.type(screen.getByLabelText(/^Đơn vị tính/), 'chai')
}

beforeAll(() => {
  // jsdom thiếu các API này: form cuộn lên đầu khi báo lỗi, lưới ảnh tạo URL xem trước
  Element.prototype.scrollTo = vi.fn()
  URL.createObjectURL = vi.fn(() => 'blob:preview')
  URL.revokeObjectURL = vi.fn()
})
beforeEach(() => vi.clearAllMocks())

describe('create product', () => {
  it('requires a barcode on every new variant', async () => {
    const { onSubmit } = renderForm()
    await waitForTax()
    await fillGeneral()
    await fillVariant(1, { sku: 'NS-500', name: 'Chai 500ml', cost: '5000', sale: '8000' })
    await userEvent.click(screen.getByRole('button', { name: 'Tạo sản phẩm' }))
    expect(await screen.findByText('Mỗi biến thể cần có mã vạch')).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('rejects duplicate barcodes between variants', async () => {
    const { onSubmit } = renderForm()
    await waitForTax()
    await fillGeneral()
    await fillVariant(1, { sku: 'NS-500', barcode: '893001', name: 'Chai 500ml', cost: '5000', sale: '8000' })
    await userEvent.click(screen.getByRole('button', { name: 'Thêm biến thể' }))
    await fillVariant(2, { sku: 'NS-1500', barcode: '893001', name: 'Chai 1,5l', cost: '9000', sale: '12000' })
    await userEvent.click(screen.getByRole('button', { name: 'Tạo sản phẩm' }))
    expect(await screen.findByText('Mã vạch giữa các biến thể không được trùng nhau')).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('sends the product with numeric prices, category and new images', async () => {
    const { onSubmit, onCancel } = renderForm()
    await waitForTax()
    await fillGeneral()
    await userEvent.click(screen.getByRole('combobox', { name: 'Nhóm sản phẩm' }))
    await userEvent.click(await screen.findByRole('option', { name: 'Đồ uống' }))
    await userEvent.selectOptions(screen.getByLabelText(/^Mức VAT/), '8')
    await fillVariant(1, { sku: 'NS-500', barcode: '893001', name: 'Chai 500ml', cost: '5000', sale: '8000' })
    await userEvent.type(screen.getByLabelText('Thuộc tính dòng 1'), '{{"volume_ml": 500}')

    const file = new File(['x'], 'chai.png', { type: 'image/png' })
    const input = document.querySelector<HTMLInputElement>('input[type=file]')
    expect(input).not.toBeNull()
    await userEvent.upload(input as HTMLInputElement, file)
    expect(screen.getByRole('button', { name: 'Bỏ ảnh chai.png' })).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Tạo sản phẩm' }))
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1))
    const { payload, images } = lastSubmission(onSubmit)
    expect(payload).toEqual({
      productRequest: {
        name: 'Nước suối',
        description: undefined,
        categoryId: 3,
        unit: 'chai',
        taxCategoryId: 8
      },
      createProductVariants: [
        {
          sku: 'NS-500',
          barcode: '893001',
          variantName: 'Chai 500ml',
          attributes: { volume_ml: 500 },
          costPrice: 5000,
          salePrice: 8000,
          minimumStock: 0
        }
      ]
    })
    expect(images).toEqual([file])
    await waitFor(() => expect(onCancel).toHaveBeenCalled())
  })

  it('keeps the form open when saving fails', async () => {
    const { onSubmit, onCancel } = renderForm(
      null,
      vi.fn(() => Promise.resolve(false))
    )
    await waitForTax()
    await fillGeneral()
    await fillVariant(1, { sku: 'NS-500', barcode: '893001', name: 'Chai 500ml', cost: '5000', sale: '8000' })
    await userEvent.click(screen.getByRole('button', { name: 'Tạo sản phẩm' }))
    await waitFor(() => expect(onSubmit).toHaveBeenCalled())
    expect(onCancel).not.toHaveBeenCalled()
    expect(screen.getByRole('button', { name: 'Tạo sản phẩm' })).toBeEnabled()
  })

  it('creates a category from inside the form and selects it', async () => {
    createCategory.mockResolvedValue({ data: { message: 'Tạo nhóm hàng thành công', data: { id: 4 } } })
    const { onCategoryCreated } = renderForm()
    await waitForTax()
    await userEvent.click(screen.getByRole('button', { name: 'Nhóm mới' }))
    const dialog = await screen.findByRole('dialog', { name: 'Thêm nhóm hàng mới' })
    await userEvent.type(within(dialog).getByLabelText(/^Tên nhóm hàng/), 'Bánh kẹo')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo nhóm hàng' }))
    await waitFor(() => expect(createCategory).toHaveBeenCalledWith({ name: 'Bánh kẹo', maxDiscountRate: null }))
    expect(onCategoryCreated).toHaveBeenCalled()
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Thêm nhóm hàng mới' })).toBeNull())
    expect(screen.getByRole('combobox', { name: 'Nhóm sản phẩm' })).toHaveValue('Bánh kẹo')
  })
})

const editingProduct: ProductDetail = {
  productSumary: {
    productId: 9,
    name: 'Sữa tươi',
    description: 'Hộp giấy',
    unit: 'hộp',
    categoryId: 3,
    categoryName: 'Đồ uống',
    taxCategoryId: 8,
    taxName: 'VAT 8%',
    taxRate: 8,
    totalVariant: 2,
    totalQuantity: 40
  },
  productVariantSumaries: [
    {
      productVariantId: 11,
      sku: 'ST-180',
      barcode: null,
      variantName: 'Hộp 180ml',
      unit: 'hộp',
      attributes: null,
      costPrice: 6000,
      salePrice: 9000,
      minimumStock: 5,
      stockQuantity: 30
    },
    {
      productVariantId: 12,
      sku: 'ST-1L',
      barcode: '893555',
      variantName: 'Hộp 1 lít',
      unit: 'hộp',
      attributes: { volume_ml: 1000 },
      costPrice: 25000,
      salePrice: 32000,
      minimumStock: 2,
      stockQuantity: 10
    }
  ],
  images: [
    { id: 1, fileName: 'a.jpg', url: 'a.jpg', isPrimary: true, fileSize: 2048 },
    { id: 2, fileName: 'b.jpg', url: 'b.jpg', isPrimary: false, fileSize: 4096 }
  ]
}

describe('edit product', () => {
  it('fills the form and keeps a missing old barcode as undefined', async () => {
    const { onSubmit } = renderForm(editingProduct)
    expect(screen.getByLabelText(/^Tên sản phẩm/)).toHaveValue('Sữa tươi')
    expect(screen.getByRole('combobox', { name: 'Nhóm sản phẩm' })).toHaveValue('Đồ uống')
    expect(screen.getByLabelText('Giá bán dòng 2')).toHaveValue('32.000')
    await waitFor(() => expect(screen.getByLabelText(/^Mức VAT/)).toHaveValue('8'))

    await userEvent.click(screen.getByRole('button', { name: 'Lưu thay đổi' }))
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1))
    const payload = lastSubmission(onSubmit).payload as UpdateProductRequest
    expect(payload.variants?.[0]).toEqual({
      id: 11,
      sku: 'ST-180',
      barcode: undefined,
      variantName: 'Hộp 180ml',
      attributes: null,
      // còn tồn kho: giá vốn khóa, không gửi để backend giữ giá bình quân
      costPrice: undefined,
      salePrice: 9000,
      minimumStock: 5
    })
    expect(payload.variants?.[1]).toMatchObject({ id: 12, barcode: '893555', attributes: { volume_ml: 1000 } })
    expect(payload).toMatchObject({
      name: 'Sữa tươi',
      description: 'Hộp giấy',
      categoryId: 3,
      unit: 'hộp',
      taxCategoryId: 8,
      deleteVariantIds: [],
      deleteImageIds: [],
      primaryImageId: 1
    })
  })

  it('locks the cost of a variant in stock and lets an out-of-stock variant set its cost', async () => {
    const product: ProductDetail = {
      ...editingProduct,
      productVariantSumaries: [
        editingProduct.productVariantSumaries[0],
        { ...editingProduct.productVariantSumaries[1], stockQuantity: 0 }
      ]
    }
    const { onSubmit } = renderForm(product)
    await waitFor(() => expect(screen.getByLabelText(/^Mức VAT/)).toHaveValue('8'))

    expect(screen.getByLabelText('Giá vốn dòng 1')).toBeDisabled()
    expect(screen.getByText(/không sửa tay/)).toBeInTheDocument()
    const openCost = screen.getByLabelText('Giá vốn dòng 2')
    expect(openCost).toBeEnabled()
    await userEvent.clear(openCost)
    await userEvent.type(openCost, '26000')

    await userEvent.click(screen.getByRole('button', { name: 'Lưu thay đổi' }))
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1))
    const payload = lastSubmission(onSubmit).payload as UpdateProductRequest
    expect(payload.variants?.[0].costPrice).toBeUndefined()
    expect(payload.variants?.[1].costPrice).toBe(26000)
  })

  it('requires a barcode only on newly added variants', async () => {
    const { onSubmit } = renderForm(editingProduct)
    await waitFor(() => expect(screen.getByLabelText(/^Mức VAT/)).toHaveValue('8'))
    await userEvent.click(screen.getByRole('button', { name: 'Thêm biến thể' }))
    await fillVariant(3, { sku: 'ST-500', name: 'Hộp 500ml', cost: '12000', sale: '16000' })
    await userEvent.click(screen.getByRole('button', { name: 'Lưu thay đổi' }))
    expect(await screen.findByText('Biến thể mới cần có mã vạch')).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('sends deleted images, the new primary image and removed variants', async () => {
    const { onSubmit } = renderForm(editingProduct)
    await waitFor(() => expect(screen.getByLabelText(/^Mức VAT/)).toHaveValue('8'))

    // Xóa ảnh đang là ảnh chính thì bỏ luôn ảnh chính, rồi chọn ảnh 2
    await userEvent.click(screen.getByRole('button', { name: 'Xóa ảnh a.jpg' }))
    expect(screen.getByRole('button', { name: 'Khôi phục ảnh a.jpg' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Ảnh chính a.jpg' })).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'Ảnh chính b.jpg' }))
    expect(screen.getByRole('button', { name: 'Ảnh chính b.jpg' })).toHaveAttribute('aria-pressed', 'true')

    await userEvent.click(screen.getAllByRole('button', { name: 'Xóa biến thể' })[1])
    expect(screen.getByText('1 biến thể sẽ bị xóa khi lưu')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Lưu thay đổi' }))
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1))
    const payload = lastSubmission(onSubmit).payload as UpdateProductRequest
    expect(payload.deleteImageIds).toEqual([1])
    expect(payload.primaryImageId).toBe(2)
    expect(payload.deleteVariantIds).toEqual([12])
    expect(payload.variants).toHaveLength(1)
  })

  it('restores a deleted image and a removed variant', async () => {
    const { onSubmit } = renderForm(editingProduct)
    await waitFor(() => expect(screen.getByLabelText(/^Mức VAT/)).toHaveValue('8'))

    await userEvent.click(screen.getByRole('button', { name: 'Xóa ảnh b.jpg' }))
    await userEvent.click(screen.getByRole('button', { name: 'Khôi phục ảnh b.jpg' }))
    await userEvent.click(screen.getAllByRole('button', { name: 'Xóa biến thể' })[1])
    await userEvent.click(screen.getByRole('button', { name: 'Khôi phục biến thể Hộp 1 lít · ST-1L' }))
    expect(screen.queryByText('1 biến thể sẽ bị xóa khi lưu')).toBeNull()

    await userEvent.click(screen.getByRole('button', { name: 'Lưu thay đổi' }))
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1))
    const payload = lastSubmission(onSubmit).payload as UpdateProductRequest
    expect(payload.deleteImageIds).toEqual([])
    expect(payload.primaryImageId).toBe(1)
    expect(payload.deleteVariantIds).toEqual([])
    expect(payload.variants?.map((v) => v.id)).toEqual([11, 12])
  })

  it('does not let the last variant be removed', async () => {
    const single: ProductDetail = {
      ...editingProduct,
      productVariantSumaries: [editingProduct.productVariantSumaries[0]]
    }
    renderForm(single)
    await userEvent.click(screen.getByRole('button', { name: 'Xóa biến thể' }))
    expect(await screen.findByText('Sản phẩm phải có ít nhất một biến thể')).toBeInTheDocument()
    expect(screen.getByLabelText('SKU dòng 1')).toHaveValue('ST-180')
  })
})

describe('invalid number text is never saved as "no value" (review Đợt 2)', () => {
  const renderCategoryForm = (onSubmit = vi.fn(() => Promise.resolve(true))) => {
    render(<CategoryFormModal open onCancel={vi.fn()} onSubmit={onSubmit} />)
    return onSubmit
  }

  it('category form: invalid "Trần chiết khấu" blocks saving and shows the error at the field', async () => {
    const onSubmit = renderCategoryForm()
    await userEvent.type(screen.getByLabelText(/^Tên nhóm hàng/), 'Đồ uống')
    await userEvent.type(screen.getByLabelText(/^Trần chiết khấu/), 'abc')
    await userEvent.click(screen.getByRole('button', { name: 'Tạo nhóm hàng' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Giá trị không hợp lệ')
    expect(onSubmit).not.toHaveBeenCalled()

    // Enter gửi form mà không rời ô cũng bị chặn
    await userEvent.type(screen.getByLabelText(/^Trần chiết khấu/), '{Enter}')
    expect(onSubmit).not.toHaveBeenCalled()

    await userEvent.clear(screen.getByLabelText(/^Trần chiết khấu/))
    await userEvent.type(screen.getByLabelText(/^Trần chiết khấu/), '12.5')
    await userEvent.click(screen.getByRole('button', { name: 'Tạo nhóm hàng' }))
    await waitFor(() => expect(onSubmit).toHaveBeenCalledWith({ name: 'Đồ uống', maxDiscountRate: 12.5 }, undefined))
  })

  it('category form: pressing Enter in an invalid "Trần chiết khấu" does not save null', async () => {
    const onSubmit = renderCategoryForm()
    await userEvent.type(screen.getByLabelText(/^Tên nhóm hàng/), 'Đồ uống')
    await userEvent.type(screen.getByLabelText(/^Trần chiết khấu/), 'abc{Enter}')
    expect(await screen.findByRole('alert')).toHaveTextContent('Giá trị không hợp lệ')
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('category form: an empty "Trần chiết khấu" still saves as no limit', async () => {
    const onSubmit = renderCategoryForm()
    await userEvent.type(screen.getByLabelText(/^Tên nhóm hàng/), 'Đồ uống')
    await userEvent.type(screen.getByLabelText(/^Trần chiết khấu/), 'abc')
    await userEvent.tab()
    await userEvent.clear(screen.getByLabelText(/^Trần chiết khấu/))
    await userEvent.click(screen.getByRole('button', { name: 'Tạo nhóm hàng' }))
    await waitFor(() => expect(onSubmit).toHaveBeenCalledWith({ name: 'Đồ uống', maxDiscountRate: null }, undefined))
  })

  it('product form: invalid "Tồn tối thiểu" is blocked by validate() instead of being sent as 0', async () => {
    const { onSubmit } = renderForm()
    await waitForTax()
    await fillGeneral()
    await fillVariant(1, { sku: 'NS-500', barcode: '893001', name: 'Chai 500ml', cost: '5000', sale: '8000' })
    const minStock = screen.getByLabelText('Tồn tối thiểu dòng 1')
    await userEvent.clear(minStock)
    await userEvent.type(minStock, 'abc')
    await userEvent.click(screen.getByRole('button', { name: 'Tạo sản phẩm' }))
    expect(await screen.findByText('Tồn tối thiểu dòng 1: Giá trị không hợp lệ')).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()

    await userEvent.clear(minStock)
    await userEvent.type(minStock, '2.5')
    await userEvent.click(screen.getByRole('button', { name: 'Tạo sản phẩm' }))
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1))
    const payload = lastSubmission(onSubmit).payload as CreateProductRequest
    expect(payload.createProductVariants[0].minimumStock).toBe(2.5)
  })

  it('product form: invalid money text names the field and the row', async () => {
    const { onSubmit } = renderForm()
    await waitForTax()
    await fillGeneral()
    await fillVariant(1, { sku: 'NS-500', barcode: '893001', name: 'Chai 500ml', cost: '-5', sale: '8000' })
    await userEvent.click(screen.getByRole('button', { name: 'Tạo sản phẩm' }))
    expect(await screen.findByText('Giá vốn dòng 1: Giá trị tối thiểu là 0')).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('product form: removing a row drops its input error', async () => {
    const { onSubmit } = renderForm(editingProduct)
    await waitFor(() => expect(screen.getByLabelText(/^Mức VAT/)).toHaveValue('8'))
    const minStock = screen.getByLabelText('Tồn tối thiểu dòng 2')
    await userEvent.clear(minStock)
    await userEvent.type(minStock, 'abc')
    await userEvent.tab()
    await userEvent.click(screen.getAllByRole('button', { name: 'Xóa biến thể' })[1])
    await userEvent.click(screen.getByRole('button', { name: 'Lưu thay đổi' }))
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1))
  })
})

describe('variant table layout (review Đợt 2)', () => {
  it('keeps the input columns narrow enough for the xl dialog, at least up to "Giá bán"', async () => {
    renderForm(editingProduct)
    const headers = screen.getAllByRole('columnheader')
    const widths = headers.map((th) => Number.parseFloat(th.style.width) || 0)
    const names = headers.map((th) => th.textContent ?? '')
    // Thân hộp thoại xl: 1120 − 2×22 (lề) − 2 (viền thẻ) = 1074 px
    const upToSalePrice = widths.slice(0, names.indexOf('Giá bán') + 1).reduce((sum, w) => sum + w, 0)
    expect(upToSalePrice).toBeLessThanOrEqual(1074)
    // Mọi cột có chiều rộng cố định, trừ cột thuộc tính (lấy phần còn lại), cộng lại vẫn chừa chỗ cho nó
    expect(widths.filter((_, i) => names[i] !== 'Thuộc tính (JSON)').every((w) => w > 0)).toBe(true)
    expect(widths.reduce((sum, w) => sum + w, 0) + 160).toBeLessThanOrEqual(1074)
    // Tiêu đề "Tồn tối thiểu" không xuống dòng cần ~103 px (đo trên Chromium)
    expect(widths[names.indexOf('Tồn tối thiểu')]).toBeLessThanOrEqual(104)
  })
})

describe('gợi ý mức VAT từ AI (Luồng 2)', () => {
  const MISMATCH = {
    verdict: 'mismatch',
    rule_code: 'category_mapping',
    severity: 'high',
    suggested_rate: 8,
    suggested_treatment: 'TAXABLE',
    suggested_tax_category_id: 8,
    reasoning: 'Nhóm hàng có thuế suất xác định trong bảng luật của kế toán.',
    legal_basis: [],
    job_id: null
  }

  it('lệch mức thì cảnh báo dưới ô Mức VAT; "Dùng loại thuế đề xuất" chọn đúng loại thuế', async () => {
    taxCheck.mockResolvedValue({ data: MISMATCH })
    const onSubmit = vi.fn(() => Promise.resolve(true))
    renderForm(null, onSubmit, true)
    await waitForTax()
    await userEvent.click(screen.getByRole('combobox', { name: 'Nhóm sản phẩm' }))
    await userEvent.click(await screen.findByRole('option', { name: 'Đồ uống' }))
    await userEvent.type(screen.getByLabelText(/^Tên sản phẩm/), 'Nước suối')

    expect(await screen.findByText('Mức VAT có thể chưa đúng', {}, { timeout: 3000 })).toBeInTheDocument()
    expect(screen.getByText('Nhóm hàng có thuế suất xác định trong bảng luật của kế toán.')).toBeInTheDocument()
    expect(screen.getByText('8% · Chịu thuế')).toBeInTheDocument()
    expect(taxCheck).toHaveBeenLastCalledWith({
      id: null,
      name: 'Nước suối',
      category: 'Đồ uống',
      category_id: 3,
      tax_category_id: 7
    })

    await userEvent.click(screen.getByRole('button', { name: 'Dùng loại thuế đề xuất' }))
    expect(screen.getByLabelText(/^Mức VAT/)).toHaveValue('8')
  })

  it('khớp luật thì chỉ hiện một dòng nhỏ; lỗi mạng hay 403 thì không hiện gì', async () => {
    taxCheck.mockResolvedValue({ data: { ...MISMATCH, verdict: 'ok', suggested_tax_category_id: null } })
    renderForm(null, undefined, true)
    await waitForTax()
    await userEvent.type(screen.getByLabelText(/^Tên sản phẩm/), 'Nước suối')
    expect(await screen.findByText('Mức VAT khớp quy tắc thuế đã biết', {}, { timeout: 3000 })).toBeInTheDocument()

    taxCheck.mockRejectedValue(
      Object.assign(new Error('403'), {
        isAxiosError: true,
        response: { status: 403, data: { code: 'role_forbidden' } }
      })
    )
    await userEvent.selectOptions(screen.getByLabelText(/^Mức VAT/), '8')
    await waitFor(() => expect(taxCheck).toHaveBeenLastCalledWith(expect.objectContaining({ tax_category_id: 8 })), {
      timeout: 3000
    })
    expect(screen.queryByText('Mức VAT khớp quy tắc thuế đã biết')).toBeNull()
    expect(screen.queryByText('Mức VAT có thể chưa đúng')).toBeNull()
  })

  it('vai trò không có quyền Cảnh báo thuế thì không gọi AI', async () => {
    taxCheck.mockResolvedValue({ data: MISMATCH })
    renderForm()
    await waitForTax()
    await userEvent.type(screen.getByLabelText(/^Tên sản phẩm/), 'Nước suối')
    await new Promise((resolve) => setTimeout(resolve, TAX_CHECK_DEBOUNCE_MS + 200))
    expect(taxCheck).not.toHaveBeenCalled()
    expect(screen.queryByText('Mức VAT có thể chưa đúng')).toBeNull()
  })
})
