import { useEffect, useRef, useState } from 'react'
import {
  Alert,
  Button,
  Card,
  Combobox,
  DataTable,
  Dialog,
  Field,
  IconButton,
  ImageUploadGrid,
  Input,
  MoneyInput,
  NumberInput,
  Select,
  Textarea,
  type DataColumn
} from '@/shared/design-system'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import categoryService from '@/shared/services/category.service'
import taxCategoryService from '@/shared/services/tax-category.service'
import type { Category, CreateCategoryRequest } from '@/shared/types/category.type'
import type {
  CreateProductRequest,
  ProductDetail,
  ProductImage,
  UpdateProductRequest
} from '@/shared/types/product.type'
import type { TaxCategory } from '@/shared/types/tax-category.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import CategoryFormModal from '../category-form-modal'
import TaxCheckHint from '../tax-check-hint'
import useTaxCheck from '../../hooks/use-tax-check'
import { formatFileSize, formatStock, parseAttributes } from '../../product.util'

interface ProductFormModalProps {
  open: boolean
  /** Có giá trị = mở form ở chế độ sửa */
  product?: ProductDetail | null
  categories: Category[]
  isCategoryLoading: boolean
  onCancel: () => void
  onSubmit: (submission: { payload: CreateProductRequest | UpdateProductRequest; images: File[] }) => Promise<boolean>
  /** Gọi sau khi tạo nhóm hàng nhanh để trang cha tải lại danh sách nhóm */
  onCategoryCreated: () => void
  /** Người dùng có quyền Cảnh báo thuế (TAX_ALERT_ROLES): hiện gợi ý mức VAT từ /ai/tax/check */
  canCheckTax?: boolean
}

interface VariantRow {
  key: string
  id?: number
  sku: string
  barcode: string
  // Barcode gốc từ API (có thể null) để biết có cần gửi yêu cầu xóa barcode hay không
  originalBarcode?: string | null
  variantName: string
  costPrice: number | null
  salePrice: number | null
  minimumStock: number | null
  attributesText: string
  // Biến thể đã có trong kho: giá vốn là bình quân gia quyền, chỉ đổi khi nhập hàng hoặc nhận hàng trả lại
  costLocked?: boolean
}

let rowKeySeed = 0

const createEmptyVariant = (): VariantRow => ({
  key: `variant-row-${rowKeySeed++}`,
  sku: '',
  barcode: '',
  variantName: '',
  costPrice: null,
  salePrice: null,
  minimumStock: 0,
  attributesText: ''
})

const normalizeMoney = (value: number | null) => (value === null ? null : Math.round(value * 100) / 100)

// Các ô số trong bảng biến thể: ô cho null cả khi trống lẫn khi gõ sai, nên câu lỗi của chữ gõ sai được giữ riêng
const NUMBER_COLUMNS = { costPrice: 'Giá vốn', salePrice: 'Giá bán', minimumStock: 'Tồn tối thiểu' } as const

const COST_LOCKED_HINT =
  'Biến thể còn tồn kho: giá vốn tự tính lại theo bình quân gia quyền khi nhập hàng, không sửa tay được'
type NumberColumn = keyof typeof NUMBER_COLUMNS

const ProductFormModal = ({
  open,
  product,
  categories,
  isCategoryLoading,
  onCancel,
  onSubmit,
  onCategoryCreated,
  canCheckTax = false
}: ProductFormModalProps) => {
  const isEditMode = Boolean(product)

  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [unit, setUnit] = useState('')
  const [categoryId, setCategoryId] = useState<number | undefined>(undefined)
  const [taxCategoryId, setTaxCategoryId] = useState<number | undefined>(undefined)
  const [variants, setVariants] = useState<VariantRow[]>([createEmptyVariant()])
  const [removedVariantIds, setRemovedVariantIds] = useState<number[]>([])

  const [existingImages, setExistingImages] = useState<ProductImage[]>([])
  const [deletedImageIds, setDeletedImageIds] = useState<number[]>([])
  const [primaryImageId, setPrimaryImageId] = useState<number | undefined>(undefined)
  const [newImages, setNewImages] = useState<File[]>([])

  const [taxCategories, setTaxCategories] = useState<TaxCategory[]>([])
  const [isTaxLoading, setIsTaxLoading] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  // Tạo nhanh nhóm hàng ngay trong form sản phẩm, không cần rời màn hình
  const [isCategoryFormOpen, setCategoryFormOpen] = useState(false)
  const { showSuccess, showError } = useNotificationHook()

  // Vùng nội dung cuộn của modal, dùng để đưa cảnh báo ở đầu form vào tầm nhìn
  const contentRef = useRef<HTMLDivElement>(null)

  // Câu lỗi của ô số đang có chữ gõ sai, theo `${row.key}:${cột}`. Dùng ref để validate() đọc được ngay cả khi
  // ô vừa báo lỗi trong cùng cú bấm "Lưu" (rời ô rồi mới bấm)
  const numberInputErrors = useRef<Record<string, string>>({})
  const setNumberInputError = (rowKey: string, column: NumberColumn, message: string | null) => {
    const id = `${rowKey}:${column}`
    if (message) numberInputErrors.current[id] = message
    else delete numberInputErrors.current[id]
  }

  const showFormError = (message: string) => {
    setFormError(message)
    requestAnimationFrame(() => {
      contentRef.current?.parentElement?.scrollTo({ top: 0, behavior: 'smooth' })
    })
  }

  const clearFormError = () => setFormError(null)

  const handleCreateCategory = async (payload: CreateCategoryRequest) => {
    try {
      const response = await categoryService.create(payload)
      showSuccess(response.data.message)
      onCategoryCreated()
      // Chọn luôn nhóm vừa tạo để người dùng không phải mở lại select
      setCategoryId(response.data.data.id)
      return true
    } catch (error) {
      showError(getErrorMessage(error))
      return false
    }
  }

  useEffect(() => {
    if (!open) {
      setCategoryFormOpen(false)
      return
    }

    setFormError(null)
    numberInputErrors.current = {}
    setRemovedVariantIds([])
    setDeletedImageIds([])
    setNewImages([])
    setTaxCategoryId(undefined)

    if (product) {
      const summary = product.productSumary
      setName(summary.name)
      setDescription(summary.description ?? '')
      setUnit(summary.unit)
      setCategoryId(summary.categoryId ?? undefined)
      setVariants(
        product.productVariantSumaries.map((variant) => ({
          key: `variant-row-${rowKeySeed++}`,
          id: variant.productVariantId,
          sku: variant.sku ?? '',
          barcode: variant.barcode ?? '',
          originalBarcode: variant.barcode,
          variantName: variant.variantName ?? '',
          costPrice: Number(variant.costPrice),
          salePrice: Number(variant.salePrice),
          minimumStock: Number(variant.minimumStock ?? 0),
          attributesText: variant.attributes ? JSON.stringify(variant.attributes) : '',
          costLocked: Number(variant.stockQuantity ?? 0) > 0
        }))
      )
      setExistingImages(product.images)
      setPrimaryImageId(product.images.find((image) => image.isPrimary)?.id)
      return
    }

    setName('')
    setDescription('')
    setUnit('')
    setCategoryId(undefined)
    setVariants([createEmptyVariant()])
    setExistingImages([])
    setPrimaryImageId(undefined)
  }, [open, product])

  useEffect(() => {
    if (!open) return
    let isCancelled = false

    const fetchTaxCategories = async () => {
      setIsTaxLoading(true)
      try {
        const response = await taxCategoryService.getList(0, 50)
        if (isCancelled) return
        setTaxCategories(response.data.data.content)
      } catch (error) {
        if (!isCancelled) setFormError(getErrorMessage(error))
      } finally {
        if (!isCancelled) setIsTaxLoading(false)
      }
    }

    void fetchTaxCategories()
    return () => {
      isCancelled = true
    }
  }, [open])

  // Sản phẩm chi tiết chỉ trả taxName/taxRate nên khớp lại danh mục VAT theo thuế suất
  useEffect(() => {
    if (!open || taxCategoryId || taxCategories.length === 0) return

    if (product) {
      if (product.productSumary.taxCategoryId) {
        setTaxCategoryId(product.productSumary.taxCategoryId)
        return
      }
      const rate = product.productSumary.taxRate
      const matched = taxCategories.find((tax) => Number(tax.rate) === Number(rate))
      if (matched) setTaxCategoryId(matched.id)
      return
    }

    const defaultTax = taxCategories.find((tax) => Number(tax.rate) === 0) ?? taxCategories[0]
    if (defaultTax) setTaxCategoryId(defaultTax.id)
  }, [open, product, taxCategories, taxCategoryId])

  const updateVariant = (key: string, patch: Partial<VariantRow>) => {
    setVariants((current) => current.map((row) => (row.key === key ? { ...row, ...patch } : row)))
    clearFormError()
  }

  const handleAddVariant = () => {
    setVariants((current) => [...current, createEmptyVariant()])
    clearFormError()
  }

  const handleRemoveVariant = (row: VariantRow) => {
    if (variants.length === 1) {
      showFormError('Sản phẩm phải có ít nhất một biến thể')
      return
    }
    if (row.id) setRemovedVariantIds((current) => [...current, row.id as number])
    setVariants((current) => current.filter((item) => item.key !== row.key))
    for (const column of Object.keys(NUMBER_COLUMNS) as NumberColumn[]) setNumberInputError(row.key, column, null)
  }

  const handleRestoreVariant = (variantId: number) => {
    if (!product) return
    const variant = product.productVariantSumaries.find((item) => item.productVariantId === variantId)
    if (!variant) return

    setRemovedVariantIds((current) => current.filter((id) => id !== variantId))
    setVariants((current) => [
      ...current,
      {
        key: `variant-row-${rowKeySeed++}`,
        id: variant.productVariantId,
        sku: variant.sku ?? '',
        barcode: variant.barcode ?? '',
        originalBarcode: variant.barcode,
        variantName: variant.variantName ?? '',
        costPrice: Number(variant.costPrice),
        salePrice: Number(variant.salePrice),
        minimumStock: Number(variant.minimumStock ?? 0),
        attributesText: variant.attributes ? JSON.stringify(variant.attributes) : '',
        costLocked: Number(variant.stockQuantity ?? 0) > 0
      }
    ])
  }

  const handleToggleDeleteImage = (image: ProductImage) => {
    const isDeleted = deletedImageIds.includes(image.id)
    setDeletedImageIds((current) => (isDeleted ? current.filter((id) => id !== image.id) : [...current, image.id]))
    if (!isDeleted && primaryImageId === image.id) setPrimaryImageId(undefined)
  }

  // Lưới ảnh báo theo id; logic xóa/khôi phục vẫn đi qua handleToggleDeleteImage như cũ
  const handleToggleDeleteImageById = (imageId: number) => {
    const image = existingImages.find((item) => item.id === imageId)
    if (image) handleToggleDeleteImage(image)
  }

  // Tối đa 10 ảnh mới mỗi lần lưu, như giới hạn của Upload trước đây
  const handleNewImagesChange = (files: File[]) => setNewImages(files.slice(0, 10))

  const validate = () => {
    if (!name.trim()) return 'Vui lòng nhập tên sản phẩm'
    if (!unit.trim()) return 'Vui lòng nhập đơn vị tính'
    if (!taxCategoryId) return 'Vui lòng chọn mức VAT áp dụng'
    if (variants.length === 0) return 'Sản phẩm phải có ít nhất một biến thể'

    // Chữ gõ sai trong ô số không được coi là "bỏ trống" (sẽ thành 0 hoặc null khi gửi)
    for (const [index, row] of variants.entries()) {
      for (const column of Object.keys(NUMBER_COLUMNS) as NumberColumn[]) {
        const message = numberInputErrors.current[`${row.key}:${column}`]
        if (message) return `${NUMBER_COLUMNS[column]} dòng ${index + 1}: ${message}`
      }
    }

    const skus = variants.map((row) => row.sku.trim())
    const barcodes = variants.map((row) => row.barcode.trim())
    if (skus.some((sku) => !sku)) return 'Mỗi biến thể cần có SKU'
    // Barcode của biến thể cũ có thể null trong dữ liệu seed; chỉ bắt buộc với biến thể mới
    const hasMissingBarcode = variants.some((row) => (!isEditMode || !row.id) && !row.barcode.trim())
    if (hasMissingBarcode) {
      return isEditMode ? 'Biến thể mới cần có mã vạch' : 'Mỗi biến thể cần có mã vạch'
    }
    if (new Set(skus).size !== skus.length) return 'SKU giữa các biến thể không được trùng nhau'
    const filledBarcodes = barcodes.filter((barcode) => Boolean(barcode))
    if (new Set(filledBarcodes).size !== filledBarcodes.length) {
      return 'Mã vạch giữa các biến thể không được trùng nhau'
    }

    for (const row of variants) {
      if (!row.variantName.trim()) return 'Mỗi biến thể cần có tên'
      if (row.costPrice === null || row.costPrice < 0) return 'Giá vốn phải lớn hơn hoặc bằng 0'
      if (row.salePrice === null || row.salePrice < 0) return 'Giá bán phải lớn hơn hoặc bằng 0'
      if (row.minimumStock !== null && row.minimumStock < 0) return 'Tồn tối thiểu không được âm'
      try {
        parseAttributes(row.attributesText)
      } catch (error) {
        return error instanceof Error ? error.message : 'Thuộc tính không hợp lệ'
      }
    }

    return null
  }

  const handleSubmit = async () => {
    const errorMessage = validate()
    if (errorMessage) {
      showFormError(errorMessage)
      return
    }

    const parsedVariants = variants.map((row) => {
      const barcode = row.barcode.trim()
      return {
        id: row.id,
        sku: row.sku.trim(),
        // Biến thể cũ đang không có barcode thì bỏ trống field để backend giữ nguyên null
        barcode: row.id && !barcode && !row.originalBarcode ? undefined : barcode,
        variantName: row.variantName.trim(),
        attributes: parseAttributes(row.attributesText),
        // Không gửi giá vốn đang khóa: backend giữ nguyên giá bình quân
        costPrice: row.costLocked ? undefined : (row.costPrice as number),
        salePrice: row.salePrice as number,
        minimumStock: row.minimumStock ?? 0
      }
    })

    const payload: CreateProductRequest | UpdateProductRequest = product
      ? {
          name: name.trim(),
          description: description.trim(),
          categoryId: categoryId ?? null,
          unit: unit.trim(),
          taxCategoryId,
          variants: parsedVariants,
          deleteVariantIds: removedVariantIds,
          deleteImageIds: deletedImageIds,
          primaryImageId
        }
      : {
          productRequest: {
            name: name.trim(),
            description: description.trim() || undefined,
            categoryId: categoryId ?? null,
            unit: unit.trim(),
            taxCategoryId: taxCategoryId as number
          },
          createProductVariants: parsedVariants.map((variant) => ({
            sku: variant.sku,
            barcode: variant.barcode ?? '',
            variantName: variant.variantName,
            attributes: variant.attributes,
            // sản phẩm mới chưa có tồn kho nên không dòng nào bị khóa giá vốn
            costPrice: variant.costPrice as number,
            salePrice: variant.salePrice,
            minimumStock: variant.minimumStock
          }))
        }

    const files = newImages

    setIsSubmitting(true)
    try {
      const isSaved = await onSubmit({ payload, images: files })
      if (isSaved) onCancel()
    } finally {
      setIsSubmitting(false)
    }
  }

  // Ô trong bảng không có nhãn riêng nên gắn aria-label theo cột và số dòng
  const cellLabel = (column: string, row: VariantRow) => `${column} dòng ${variants.indexOf(row) + 1}`

  const columns: DataColumn<VariantRow>[] = [
    {
      key: 'sku',
      title: 'SKU',
      width: 160,
      render: (row) => (
        <Input
          size='sm'
          inputStyle={{ fontFamily: 'var(--font-mono)' }}
          aria-label={cellLabel('SKU', row)}
          value={row.sku}
          onChange={(event) => updateVariant(row.key, { sku: event.target.value })}
          maxLength={50}
          placeholder='VD: NW-500'
        />
      )
    },
    {
      key: 'barcode',
      title: 'Mã vạch',
      width: 150,
      render: (row) => (
        <Input
          size='sm'
          inputStyle={{ fontFamily: 'var(--font-mono)' }}
          aria-label={cellLabel('Mã vạch', row)}
          value={row.barcode}
          onChange={(event) => updateVariant(row.key, { barcode: event.target.value })}
          maxLength={50}
          placeholder='Mã quét POS'
        />
      )
    },
    {
      key: 'variantName',
      title: 'Tên biến thể',
      width: 160,
      render: (row) => (
        <Input
          size='sm'
          aria-label={cellLabel('Tên biến thể', row)}
          value={row.variantName}
          onChange={(event) => updateVariant(row.key, { variantName: event.target.value })}
          maxLength={255}
          placeholder='VD: Chai 500ml'
        />
      )
    },
    {
      key: 'costPrice',
      title: 'Giá vốn',
      width: 132,
      render: (row) => (
        <MoneyInput
          size='sm'
          aria-label={cellLabel('Giá vốn', row)}
          value={row.costPrice}
          disabled={row.costLocked}
          title={row.costLocked ? COST_LOCKED_HINT : undefined}
          onChange={(value) => updateVariant(row.key, { costPrice: normalizeMoney(value) })}
          onInvalidChange={(message) => setNumberInputError(row.key, 'costPrice', message)}
        />
      )
    },
    {
      key: 'salePrice',
      title: 'Giá bán',
      width: 132,
      render: (row) => (
        <MoneyInput
          size='sm'
          aria-label={cellLabel('Giá bán', row)}
          value={row.salePrice}
          onChange={(value) => updateVariant(row.key, { salePrice: normalizeMoney(value) })}
          onInvalidChange={(message) => setNumberInputError(row.key, 'salePrice', message)}
        />
      )
    },
    {
      key: 'minimumStock',
      title: 'Tồn tối thiểu',
      width: 104,
      // Không đặt min: số âm vẫn được nhận để validate() báo "Tồn tối thiểu không được âm"
      render: (row) => (
        <NumberInput
          size='sm'
          aria-label={cellLabel('Tồn tối thiểu', row)}
          value={row.minimumStock}
          decimals={2}
          onChange={(value) => updateVariant(row.key, { minimumStock: normalizeMoney(value) })}
          onInvalidChange={(message) => setNumberInputError(row.key, 'minimumStock', message)}
        />
      )
    },
    {
      key: 'attributes',
      title: 'Thuộc tính (JSON)',
      // Không đặt width: cột này lấy phần còn lại để cả bảng vừa hộp thoại xl
      render: (row) => (
        <Input
          size='sm'
          inputStyle={{ fontFamily: 'var(--font-mono)' }}
          aria-label={cellLabel('Thuộc tính', row)}
          value={row.attributesText}
          onChange={(event) => updateVariant(row.key, { attributesText: event.target.value })}
          placeholder='{"volume_ml": 500}'
        />
      )
    },
    {
      key: 'remove',
      title: '',
      width: 48,
      align: 'center',
      render: (row) => (
        <IconButton
          icon='delete'
          label='Xóa biến thể'
          size='sm'
          variant='danger-ghost'
          tooltip={false}
          onClick={() => handleRemoveVariant(row)}
          disabled={isSubmitting}
        />
      )
    }
  ]

  const removedVariants = product
    ? product.productVariantSumaries.filter((variant) => removedVariantIds.includes(variant.productVariantId))
    : []

  const selectedCategory = categories.find((category) => category.id === categoryId) ?? null

  // Gợi ý mức VAT theo luật cố định của AI; chỉ gợi ý, không chặn lưu
  const taxCheck = useTaxCheck({
    enabled: open && canCheckTax,
    product: {
      id: product?.productSumary.productId ?? null,
      name,
      category: selectedCategory?.name ?? null,
      category_id: categoryId ?? null,
      tax_category_id: taxCategoryId ?? null
    }
  })

  return (
    <>
      <Dialog
        open={open}
        size='xl'
        icon='shopping'
        title={isEditMode ? 'Cập nhật sản phẩm' : 'Thêm sản phẩm mới'}
        description={
          isEditMode
            ? `Sửa thông tin, biến thể và hình ảnh · ${product?.productSumary.name ?? ''}`
            : 'Sản phẩm cần ít nhất một biến thể; ảnh đầu tiên sẽ là ảnh đại diện.'
        }
        onClose={isSubmitting ? undefined : onCancel}
        footer={
          <>
            <Button variant='secondary' onClick={onCancel} disabled={isSubmitting}>
              Hủy
            </Button>
            <Button variant='primary' loading={isSubmitting} onClick={() => void handleSubmit()}>
              {isEditMode ? 'Lưu thay đổi' : 'Tạo sản phẩm'}
            </Button>
          </>
        }
      >
        {/* Thẻ này nằm ngay trong thân hộp thoại (vùng cuộn) nên showFormError cuộn phần tử cha lên đầu */}
        <div ref={contentRef} className='flex flex-col gap-4'>
          {formError && <Alert tone='danger' title={formError} />}

          <div className='grid grid-cols-1 gap-4 sm:grid-cols-2'>
            <Field label='Tên sản phẩm' htmlFor='product-name' required>
              <Input
                id='product-name'
                data-autofocus
                value={name}
                onChange={(event) => {
                  setName(event.target.value)
                  clearFormError()
                }}
                maxLength={255}
                placeholder='VD: Nước suối đóng chai'
              />
            </Field>

            <Field label='Đơn vị tính' htmlFor='product-unit' required>
              <Input
                id='product-unit'
                value={unit}
                onChange={(event) => {
                  setUnit(event.target.value)
                  clearFormError()
                }}
                maxLength={50}
                placeholder='VD: chai, hộp, gói'
              />
            </Field>

            <Field label='Nhóm sản phẩm' hint='Không bắt buộc; dùng để lọc và áp trần chiết khấu.'>
              <div className='flex gap-2'>
                <div className='min-w-0 flex-1'>
                  <Combobox<Category>
                    aria-label='Nhóm sản phẩm'
                    value={selectedCategory}
                    onChange={(category) => setCategoryId(category?.id)}
                    options={categories}
                    getKey={(category) => category.id}
                    getLabel={(category) => category.name}
                    loading={isCategoryLoading}
                    placeholder='Chọn nhóm sản phẩm'
                    emptyText='Không có nhóm phù hợp'
                  />
                </div>
                <Button
                  icon='plus'
                  onClick={() => setCategoryFormOpen(true)}
                  disabled={isSubmitting}
                  title='Tạo nhóm hàng mới'
                >
                  Nhóm mới
                </Button>
              </div>
            </Field>

            <Field
              label='Mức VAT'
              htmlFor='product-tax'
              required
              hint={isTaxLoading ? 'Đang tải danh mục VAT…' : 'Chỉ chọn được mức thuế đang hiệu lực hôm nay.'}
            >
              <Select
                id='product-tax'
                value={taxCategoryId ?? ''}
                onChange={(event) => {
                  setTaxCategoryId(event.target.value ? Number(event.target.value) : undefined)
                  clearFormError()
                }}
                placeholder='Chọn mức VAT'
                error={Boolean(formError && !taxCategoryId)}
                options={taxCategories.map((tax) => ({
                  value: tax.id,
                  label: `${tax.name} (${Number(tax.rate)}%)`
                }))}
              />
              <TaxCheckHint
                result={taxCheck}
                currentTaxCategoryId={taxCategoryId}
                onApply={(id) => {
                  setTaxCategoryId(id)
                  clearFormError()
                }}
              />
            </Field>
          </div>

          <Field label='Mô tả' htmlFor='product-description' hint={`Tối đa 1000 ký tự · ${description.length}/1000`}>
            <Textarea
              id='product-description'
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              rows={2}
              maxLength={1000}
              placeholder='Mô tả ngắn về sản phẩm (không bắt buộc)'
            />
          </Field>

          <Card
            flush
            title='Biến thể sản phẩm'
            actions={
              <Button size='sm' icon='plus' onClick={handleAddVariant} disabled={isSubmitting}>
                Thêm biến thể
              </Button>
            }
          >
            <div className='border-border-subtle bg-surface-subtle text-text-secondary flex flex-wrap gap-4 border-b px-[18px] py-2 text-xs'>
              <span>
                Tổng biến thể: <strong className='sb-num text-text-strong'>{variants.length}</strong>
              </span>
              <span>
                Tổng tồn kho hiện tại:{' '}
                <strong className='sb-num text-text-strong'>
                  {formatStock(product?.productSumary.totalQuantity ?? 0)}
                </strong>
              </span>
              {variants.some((row) => row.costLocked) && (
                <span>
                  Giá vốn của biến thể còn tồn kho tự tính theo bình quân gia quyền khi nhập hàng, không sửa tay.
                </span>
              )}
            </div>

            <DataTable<VariantRow> rowKey='key' columns={columns} rows={variants} stickyHeader={false} />

            {removedVariants.length > 0 && (
              <div className='border-border-subtle border-t p-3'>
                <Alert tone='warning' title={`${removedVariants.length} biến thể sẽ bị xóa khi lưu`}>
                  <div className='mt-1 flex flex-wrap gap-1.5'>
                    {removedVariants.map((variant) => {
                      const variantLabel = `${variant.variantName} · ${variant.sku}`
                      return (
                        <Button
                          key={variant.productVariantId}
                          size='sm'
                          variant='secondary'
                          icon='undo'
                          aria-label={`Khôi phục biến thể ${variantLabel}`}
                          title='Khôi phục biến thể'
                          onClick={() => handleRestoreVariant(variant.productVariantId)}
                          disabled={isSubmitting}
                        >
                          {variantLabel}
                        </Button>
                      )
                    })}
                  </div>
                </Alert>
              </div>
            )}
          </Card>

          <Card title='Hình ảnh sản phẩm' subtitle='Ảnh hiện có · chọn ảnh đại diện hoặc xóa'>
            <ImageUploadGrid
              existing={existingImages.map((image) => ({
                id: image.id,
                url: image.url,
                name: image.fileName,
                sizeText: formatFileSize(image.fileSize)
              }))}
              deletedIds={deletedImageIds}
              primaryId={primaryImageId}
              onTogglePrimary={setPrimaryImageId}
              onToggleDelete={handleToggleDeleteImageById}
              newFiles={newImages}
              onNewFilesChange={handleNewImagesChange}
              disabled={isSubmitting}
            />
            <p className='text-text-muted mt-2 text-xs'>
              Tối đa 10 ảnh mỗi lần lưu, hỗ trợ JPG/PNG/WEBP. Ảnh đầu tiên là ảnh đại diện khi tạo mới.
            </p>
          </Card>
        </div>
      </Dialog>

      {/* Đặt ngoài hộp thoại sản phẩm để phím Tab/Enter của form nhóm không lan vào hộp thoại cha qua cây React */}
      <CategoryFormModal
        open={isCategoryFormOpen}
        onCancel={() => setCategoryFormOpen(false)}
        onSubmit={handleCreateCategory}
      />
    </>
  )
}

export default ProductFormModal
