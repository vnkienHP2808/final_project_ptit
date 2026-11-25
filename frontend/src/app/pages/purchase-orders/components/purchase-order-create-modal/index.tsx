import { useEffect, useState, type FormEvent } from 'react'
import dayjs, { type Dayjs } from 'dayjs'
import {
  Alert,
  Button,
  Combobox,
  DataTable,
  DatePicker,
  Dialog,
  Field,
  Icon,
  IconButton,
  Input,
  Money,
  MoneyInput,
  NumberInput,
  Select,
  Switch,
  Tag,
  Textarea,
  TransactionSummary,
  type DataColumn
} from '@/shared/design-system'
import useWarehouseOptions from '@/shared/hook/useWarehouseOptions'
import productService from '@/shared/services/product.service'
import taxCategoryService from '@/shared/services/tax-category.service'
import type { ProductSummary, ProductVariant } from '@/shared/types/product.type'
import type {
  ImportProductRequest,
  PurchaseOrderDetail,
  PurchaseOrderItem,
  UpdatePurchaseOrderRequest
} from '@/shared/types/purchase-order.type'
import type { TaxCategory } from '@/shared/types/tax-category.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { formatPurchaseQuantity } from '../../purchase-order.util'
import ProductSelect from '../product-select'
import SupplierSelect from '../supplier-select'

interface PurchaseOrderCreateModalProps {
  open: boolean
  /** Có giá trị = mở form ở chế độ sửa phiếu nháp */
  editOrder?: PurchaseOrderDetail | null
  onCancel: () => void
  onSubmit: (payload: ImportProductRequest | UpdatePurchaseOrderRequest) => Promise<boolean>
}

interface ImportRow {
  key: string
  productId?: number
  product?: ProductSummary
  variantId?: number
  variants: ProductVariant[]
  isVariantLoading: boolean
  quantity: number | null
  unitCost: number | null
  taxCategoryId?: number
  // Dòng đã có trên phiếu khi sửa: giữ nguyên biến thể, chỉ cho đổi số lượng/đơn giá/VAT
  isExisting?: boolean
  sku?: string
  productName?: string
  variantName?: string
  taxRate?: number
}

let rowKeySeed = 0

const createEmptyRow = (taxCategoryId?: number): ImportRow => ({
  key: `import-row-${rowKeySeed++}`,
  variants: [],
  isVariantLoading: false,
  quantity: null,
  unitCost: null,
  taxCategoryId
})

// Dựng lại dòng hàng từ chi tiết phiếu nháp, kèm tên sản phẩm/biến thể và SKU.
// Biến thể cũ không đổi tại chỗ; muốn đổi hàng thì xóa dòng và thêm dòng mới.
const createRowFromItem = (item: PurchaseOrderItem): ImportRow => ({
  key: `import-row-${rowKeySeed++}`,
  variantId: item.variantId,
  variants: [
    {
      productVariantId: item.variantId,
      sku: item.sku,
      barcode: '',
      variantName: item.sku,
      unit: item.unit,
      attributes: {},
      costPrice: Number(item.unitCost),
      salePrice: 0,
      minimumStock: 0,
      stockQuantity: 0
    }
  ],
  isVariantLoading: false,
  quantity: Number(item.quantity),
  unitCost: Number(item.unitCost),
  taxRate: Number(item.taxRate),
  isExisting: true,
  sku: item.sku,
  productName: item.productName,
  variantName: item.variantName
})

const isRowEmpty = (row: ImportRow) =>
  !row.productId && !row.variantId && row.quantity === null && row.unitCost === null

// Giữ tối đa 3 chữ số thập phân nhưng không ép hiển thị ".000" trong ô nhập
const normalizeQuantity = (value: number | null) => (value === null ? null : Math.round(value * 1000) / 1000)
// Đơn giá nhập tối đa 2 chữ số thập phân, không ép hiển thị ".00"
const normalizeUnitCost = (value: number | null) => (value === null ? null : Math.round(value * 100) / 100)

type CellField = 'quantity' | 'unitCost'

const CELL_LABELS: Record<CellField, string> = { quantity: 'Số lượng', unitCost: 'Đơn giá nhập' }

const cellKey = (rowKey: string, field: CellField) => `${rowKey}|${field}`

const DATE_INVALID_MESSAGE = 'Ngày nhập không hợp lệ hoặc là ngày trong tương lai'

const PurchaseOrderCreateModal = ({ open, editOrder, onCancel, onSubmit }: PurchaseOrderCreateModalProps) => {
  const isEditMode = Boolean(editOrder)
  const { warehouses, defaultWarehouse, isLoading: isWarehouseLoading } = useWarehouseOptions()
  const [warehouseId, setWarehouseId] = useState<number | undefined>(undefined)
  const [supplierId, setSupplierId] = useState<number | undefined>(undefined)
  const [date, setDate] = useState<Dayjs | null>(dayjs())
  const [supplierInvoiceNo, setSupplierInvoiceNo] = useState('')
  const [note, setNote] = useState('')
  const [draft, setDraft] = useState(false)
  const [rows, setRows] = useState<ImportRow[]>([createEmptyRow()])
  const [taxCategories, setTaxCategories] = useState<TaxCategory[]>([])
  const [isTaxLoading, setIsTaxLoading] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  // Câu lỗi của ô số lượng / đơn giá đang gõ sai (NumberInput trả null cho cả ô trống lẫn ô sai): còn lỗi thì khóa nút lưu
  const [cellErrors, setCellErrors] = useState<Record<string, string>>({})
  // Ô ngày còn chữ mà giá trị là null = chữ gõ sai hoặc ngày tương lai; khóa lưu thay vì gửi phiếu không có ngày
  const [hasDateText, setHasDateText] = useState(true)

  // Mỗi lần mở lại thì làm mới form; nếu đang sửa thì nạp sẵn dữ liệu phiếu nháp
  useEffect(() => {
    if (!open) return
    setWarehouseId(undefined)
    setSupplierId(undefined)
    setFormError(null)
    setCellErrors({})
    setHasDateText(true)

    if (editOrder) {
      setDate(dayjs(editOrder.date))
      setSupplierInvoiceNo(editOrder.supplierInvoiceNo ?? '')
      setNote(editOrder.note ?? '')
      setDraft(false)
      setRows(editOrder.items.map(createRowFromItem))
      return
    }

    setDate(dayjs())
    setSupplierInvoiceNo('')
    setNote('')
    setDraft(false)
    setRows([createEmptyRow()])
  }, [open, editOrder])

  // Phiếu mới chọn sẵn kho mặc định; phiếu đang sửa thì khớp lại kho theo tên API chi tiết trả về.
  // Không khớp được tên thì để trống để backend giữ nguyên kho hiện tại của phiếu.
  useEffect(() => {
    if (!open) return
    if (editOrder) {
      setWarehouseId(warehouses.find((warehouse) => warehouse.name === editOrder.warehouseName)?.id)
      return
    }
    setWarehouseId((current) => current ?? defaultWarehouse?.id)
  }, [open, editOrder, warehouses, defaultWarehouse])

  useEffect(() => {
    if (!open) return
    let isCancelled = false

    const fetchTaxCategories = async () => {
      setIsTaxLoading(true)
      try {
        const response = await taxCategoryService.getList(0, 50)
        if (isCancelled) return

        const list = response.data.data.content
        setTaxCategories(list)
        // Dòng mới mặc định VAT 0%; dòng cũ khớp lại mức VAT theo taxRate mà API chi tiết trả về
        const defaultTax = list.find((tax) => Number(tax.rate) === 0) ?? list[0]
        setRows((current) =>
          current.map((row) => {
            if (row.taxCategoryId) return row
            if (row.taxRate !== undefined) {
              const matchedTax = list.find((tax) => Number(tax.rate) === row.taxRate)
              if (matchedTax) return { ...row, taxCategoryId: matchedTax.id }
            }
            return defaultTax ? { ...row, taxCategoryId: defaultTax.id } : row
          })
        )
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

  const updateRow = (key: string, patch: Partial<ImportRow>) => {
    setRows((current) => current.map((row) => (row.key === key ? { ...row, ...patch } : row)))
  }

  const handleProductChange = async (key: string, productId?: number, product?: ProductSummary) => {
    if (!productId) {
      updateRow(key, {
        productId: undefined,
        product: undefined,
        variantId: undefined,
        variants: [],
        isVariantLoading: false
      })
      return
    }

    updateRow(key, { productId, product, variantId: undefined, variants: [], isVariantLoading: true })
    try {
      const response = await productService.getDetail(productId)
      const variants = response.data.data.productVariantSumaries
      setRows((current) =>
        current.map((row) =>
          row.key === key && row.productId === productId ? { ...row, variants, isVariantLoading: false } : row
        )
      )
    } catch (error) {
      updateRow(key, { isVariantLoading: false, variants: [] })
      setFormError(getErrorMessage(error))
    }
  }

  const handleVariantChange = (key: string, variantId?: number) => {
    const row = rows.find((item) => item.key === key)
    const variant = row?.variants.find((item) => item.productVariantId === variantId)
    updateRow(key, {
      variantId,
      // Gợi ý đơn giá nhập theo giá vốn của biến thể, người dùng vẫn sửa được
      unitCost: variant ? Number(variant.costPrice) : (row?.unitCost ?? null)
    })
  }

  const handleAddRow = () => {
    const defaultTax = taxCategories.find((tax) => Number(tax.rate) === 0) ?? taxCategories[0]
    setRows((current) => [...current, createEmptyRow(defaultTax?.id)])
  }

  const setCellError = (rowKey: string, field: CellField, message: string | null) => {
    const keyOfCell = cellKey(rowKey, field)
    setCellErrors((current) => {
      if ((current[keyOfCell] ?? null) === message) return current
      const next = { ...current }
      if (message === null) delete next[keyOfCell]
      else next[keyOfCell] = message
      return next
    })
  }

  const handleRemoveRow = (key: string) => {
    if (rows.length === 1) return
    setRows((current) => (current.length === 1 ? current : current.filter((row) => row.key !== key)))
    setCellError(key, 'quantity', null)
    setCellError(key, 'unitCost', null)
  }

  const getRowTaxRate = (row: ImportRow) => {
    const tax = taxCategories.find((item) => item.id === row.taxCategoryId)
    return tax ? Number(tax.rate) : 0
  }

  const getRowSubtotal = (row: ImportRow) => (row.quantity ?? 0) * (row.unitCost ?? 0)
  const getRowTaxAmount = (row: ImportRow) => (getRowSubtotal(row) * getRowTaxRate(row)) / 100
  const getRowTotal = (row: ImportRow) => getRowSubtotal(row) + getRowTaxAmount(row)

  const activeRows = rows.filter((row) => !isRowEmpty(row))
  const subtotal = activeRows.reduce((sum, row) => sum + getRowSubtotal(row), 0)
  const taxAmount = activeRows.reduce((sum, row) => sum + getRowTaxAmount(row), 0)
  const totalAmount = subtotal + taxAmount
  const totalQuantity = activeRows.reduce((sum, row) => sum + (row.quantity ?? 0), 0)

  const taxOptions = taxCategories.map((tax) => ({
    value: tax.id,
    label: `${tax.name} (${Number(tax.rate)}%)`
  }))

  const cellErrorLines = rows.flatMap((row, index) =>
    (['quantity', 'unitCost'] as const)
      .filter((field) => cellErrors[cellKey(row.key, field)])
      .map((field) => ({
        key: cellKey(row.key, field),
        text: `${CELL_LABELS[field]} dòng ${index + 1}: ${cellErrors[cellKey(row.key, field)]}`
      }))
  )
  const isDateInvalid = hasDateText && date === null
  const isBlocked = cellErrorLines.length > 0 || isDateInvalid

  const handleSubmit = async () => {
    if (isBlocked) return
    setFormError(null)

    if (!isEditMode && !supplierId) {
      setFormError('Vui lòng chọn nhà cung cấp trước khi lưu phiếu nhập')
      return
    }
    if (activeRows.length === 0) {
      setFormError('Phiếu nhập phải có ít nhất một sản phẩm')
      return
    }

    const invalidRow = activeRows.find(
      (row) =>
        !row.variantId ||
        !row.quantity ||
        row.quantity <= 0 ||
        row.unitCost === null ||
        row.unitCost < 0 ||
        !row.taxCategoryId
    )
    if (invalidRow) {
      setFormError('Vui lòng chọn đủ biến thể, số lượng lớn hơn 0, đơn giá nhập và mức VAT cho từng dòng hàng')
      return
    }

    const items = activeRows.map((row) => ({
      variantId: row.variantId as number,
      quantity: row.quantity as number,
      unitCost: row.unitCost as number,
      taxCategoryId: row.taxCategoryId as number
    }))

    const payload: ImportProductRequest | UpdatePurchaseOrderRequest = isEditMode
      ? {
          ...(warehouseId ? { warehouseId } : {}),
          supplierId,
          date: date ? date.format('YYYY-MM-DD') : undefined,
          supplierInvoiceNo: supplierInvoiceNo.trim(),
          note: note.trim(),
          items
        }
      : {
          ...(warehouseId ? { warehouseId } : {}),
          supplierId: supplierId as number,
          date: date ? date.format('YYYY-MM-DD') : undefined,
          supplierInvoiceNo: supplierInvoiceNo.trim() || undefined,
          note: note.trim() || undefined,
          draft,
          items
        }

    setIsSubmitting(true)
    try {
      const isSaved = await onSubmit(payload)
      if (isSaved) onCancel()
    } finally {
      setIsSubmitting(false)
    }
  }

  const columns: DataColumn<ImportRow>[] = [
    {
      key: 'product',
      title: 'Sản phẩm',
      width: 210,
      render: (row) =>
        row.isExisting ? (
          <div className='min-w-0'>
            <div className='text-text-strong font-medium'>{row.productName ?? 'Sản phẩm đã lưu trong phiếu'}</div>
          </div>
        ) : (
          <ProductSelect
            value={row.productId}
            onChange={(value, product) => {
              void handleProductChange(row.key, value, product)
            }}
            placeholder='Tìm sản phẩm'
          />
        )
    },
    {
      key: 'variant',
      title: 'Biến thể',
      width: 200,
      render: (row) =>
        row.isExisting ? (
          <div>
            {row.variantName && <div className='text-text-strong font-medium'>{row.variantName}</div>}
            <span className='sb-mono text-text-strong'>{row.sku ?? `#${row.variantId}`}</span>
            <p className='text-text-muted mt-1 text-xs'>Biến thể đã chọn · xóa dòng để đổi</p>
          </div>
        ) : (
          <Combobox<ProductVariant>
            aria-label='Biến thể'
            value={row.variants.find((variant) => variant.productVariantId === row.variantId) ?? null}
            onChange={(variant) => handleVariantChange(row.key, variant?.productVariantId)}
            options={row.variants}
            getLabel={(variant) => `${variant.variantName} · ${variant.sku}`}
            getKey={(variant) => variant.productVariantId}
            loading={row.isVariantLoading}
            disabled={!row.productId}
            placeholder={
              row.isVariantLoading ? 'Đang tải biến thể...' : row.productId ? 'Chọn biến thể' : 'Chọn sản phẩm trước'
            }
          />
        )
    },
    {
      key: 'unit',
      title: 'Đơn vị',
      width: 72,
      align: 'center',
      render: (row) => {
        const variant = row.variants.find((item) => item.productVariantId === row.variantId)
        const unit = variant?.unit || row.product?.unit
        return unit ? <span className='text-text-secondary'>{unit}</span> : <span className='text-text-muted'>—</span>
      }
    },
    {
      key: 'quantity',
      title: 'Số lượng',
      width: 100,
      render: (row) => (
        <NumberInput
          size='sm'
          aria-label='Số lượng'
          decimals={3}
          min={0}
          value={row.quantity}
          onChange={(value) => updateRow(row.key, { quantity: normalizeQuantity(value) })}
          onInvalidChange={(message) => setCellError(row.key, 'quantity', message)}
          placeholder='0'
        />
      )
    },
    {
      key: 'unitCost',
      title: 'Đơn giá nhập',
      width: 130,
      render: (row) => (
        <MoneyInput
          size='sm'
          aria-label='Đơn giá nhập'
          value={row.unitCost}
          onChange={(value) => updateRow(row.key, { unitCost: normalizeUnitCost(value) })}
          onInvalidChange={(message) => setCellError(row.key, 'unitCost', message)}
          placeholder='0'
        />
      )
    },
    {
      key: 'taxCategoryId',
      title: 'VAT',
      width: 150,
      render: (row) => (
        <Select
          size='sm'
          aria-label='VAT'
          value={row.taxCategoryId ?? ''}
          onChange={(event) =>
            updateRow(row.key, { taxCategoryId: event.target.value ? Number(event.target.value) : undefined })
          }
          options={taxOptions}
          disabled={isTaxLoading}
          placeholder={isTaxLoading ? 'Đang tải VAT...' : 'Chọn VAT'}
        />
      )
    },
    {
      key: 'lineTotal',
      title: 'Thành tiền',
      width: 120,
      align: 'num',
      render: (row) => <Money value={getRowTotal(row)} strong />
    },
    {
      key: 'remove',
      title: '',
      width: 44,
      align: 'right',
      render: (row) => (
        <IconButton
          icon='delete'
          label='Xóa dòng hàng'
          size='sm'
          variant='danger-ghost'
          tooltip={false}
          onClick={() => handleRemoveRow(row.key)}
          disabled={rows.length === 1 || isSubmitting}
        />
      )
    }
  ]

  // Theo dõi chữ trong ô ngày: gõ sai thì DatePicker trả null nhưng ô vẫn còn chữ
  const handleDateInput = (event: FormEvent<HTMLDivElement>) => {
    const input = event.currentTarget.querySelector('input')
    setHasDateText(Boolean(input?.value.trim()))
  }

  const submitLabel = isEditMode ? 'Lưu thay đổi' : draft ? 'Lưu nháp' : 'Tạo phiếu nhập'

  return (
    <Dialog
      open={open}
      onClose={() => {
        if (!isSubmitting) onCancel()
      }}
      size='xl'
      icon='shopping-cart'
      title={isEditMode ? 'Cập nhật phiếu nhập' : 'Lập phiếu nhập hàng'}
      description={
        isEditMode
          ? `Chỉ phiếu nháp mới được sửa · ${editOrder?.code ?? ''}`
          : 'Chọn nhà cung cấp, kho nhập, thêm từng dòng hàng và chốt phiếu để tăng tồn kho.'
      }
      footer={
        <>
          <Button onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button variant='primary' loading={isSubmitting} disabled={isBlocked} onClick={() => void handleSubmit()}>
            {submitLabel}
          </Button>
        </>
      }
    >
      <div className='flex flex-col gap-4'>
        <div className='grid grid-cols-1 gap-4 sm:grid-cols-2'>
          <Field
            label='Nhà cung cấp'
            required={!isEditMode}
            hint={
              isEditMode
                ? `Đang giữ nguyên: ${editOrder?.supplierName ?? '—'}. Chọn nhà cung cấp khác nếu muốn đổi.`
                : undefined
            }
          >
            <SupplierSelect
              value={supplierId}
              onChange={setSupplierId}
              placeholder={isEditMode ? 'Giữ nguyên nhà cung cấp hiện tại' : 'Chọn nhà cung cấp đang hợp tác'}
              status={formError && !isEditMode && !supplierId ? 'error' : undefined}
            />
          </Field>

          <Field
            label='Kho nhập'
            htmlFor='purchase-order-warehouse'
            hint={
              isEditMode
                ? `Đang giữ nguyên: ${editOrder?.warehouseName ?? '—'}. Chọn kho khác nếu muốn đổi.`
                : 'Hàng nhập sẽ được cộng vào tồn kho của kho này.'
            }
          >
            <Select
              id='purchase-order-warehouse'
              value={warehouseId ?? ''}
              onChange={(event) => setWarehouseId(event.target.value ? Number(event.target.value) : undefined)}
              disabled={isWarehouseLoading}
              placeholder={
                isWarehouseLoading
                  ? 'Đang tải danh sách kho…'
                  : isEditMode
                    ? 'Giữ nguyên kho hiện tại'
                    : 'Chọn kho nhập'
              }
              options={warehouses.map((warehouse) => ({
                value: warehouse.id,
                label: warehouse.isDefault ? `${warehouse.name} (mặc định)` : warehouse.name
              }))}
            />
          </Field>

          <Field
            label='Ngày nhập'
            htmlFor='purchase-order-date'
            hint='Không được chọn ngày trong tương lai.'
            error={isDateInvalid ? DATE_INVALID_MESSAGE : undefined}
          >
            <div onInput={handleDateInput}>
              <DatePicker
                id='purchase-order-date'
                value={date}
                onChange={setDate}
                maxDate={dayjs()}
                error={isDateInvalid}
              />
            </div>
          </Field>

          <Field
            label='Số hóa đơn NCC'
            htmlFor='purchase-order-invoice-no'
            hint='Tối đa 100 ký tự, nên nhập theo TT78/2021.'
          >
            <Input
              id='purchase-order-invoice-no'
              value={supplierInvoiceNo}
              onChange={(event) => setSupplierInvoiceNo(event.target.value)}
              maxLength={100}
              placeholder='Ví dụ: 0001234'
            />
          </Field>

          {isEditMode ? (
            <div className='flex flex-col justify-center gap-1.5'>
              <div className='flex items-center gap-2.5'>
                <Tag>Nháp</Tag>
                <span className='text-text-body text-sm font-medium'>Phiếu đang chờ chốt</span>
              </div>
              <span className='text-text-muted text-xs'>
                Chỉ sửa được khi phiếu còn nháp. Sau khi chốt, tồn kho và công nợ sẽ được cập nhật.
              </span>
            </div>
          ) : (
            <div className='flex flex-col justify-center gap-1.5'>
              <Switch checked={draft} onChange={(event) => setDraft(event.target.checked)} label='Lưu nháp' />
              <span className='text-text-muted text-xs'>
                {draft
                  ? 'Phiếu nháp không cập nhật tồn kho và công nợ nhà cung cấp.'
                  : 'Phiếu sẽ được chốt ngay, tăng tồn kho và ghi công nợ nhà cung cấp.'}
              </span>
            </div>
          )}
        </div>

        <Field label='Ghi chú' htmlFor='purchase-order-note' hint={`Tối đa 500 ký tự · ${note.length}/500`}>
          <Textarea
            id='purchase-order-note'
            value={note}
            onChange={(event) => setNote(event.target.value)}
            rows={2}
            maxLength={500}
            placeholder='Ghi chú cho phiếu nhập (không bắt buộc)'
          />
        </Field>

        <div className='flex flex-col gap-2'>
          <div className='flex flex-wrap items-center justify-between gap-2'>
            <span className='text-text-strong font-semibold'>Danh sách hàng nhập</span>
            <Button size='sm' icon='plus' onClick={handleAddRow} disabled={isSubmitting}>
              Thêm dòng
            </Button>
          </div>

          <div className='rounded-card border-border-subtle overflow-hidden border'>
            <DataTable<ImportRow>
              rowKey='key'
              columns={columns}
              rows={rows}
              compact
              stickyHeader={false}
              summary={
                <div className='flex flex-wrap items-start justify-between gap-6'>
                  <div className='flex min-w-[220px] flex-1 flex-col gap-1'>
                    <span className='text-text-strong font-semibold'>Tổng kết phiếu nhập</span>
                    <span className='text-text-secondary'>
                      {activeRows.length} dòng hàng · {formatPurchaseQuantity(totalQuantity)} sản phẩm
                    </span>
                    <span className='text-text-muted text-xs'>
                      Tiền hàng và thuế GTGT được tính tự động theo từng dòng hàng.
                    </span>
                  </div>
                  <div className='w-full max-w-xs shrink-0'>
                    <TransactionSummary
                      lines={[
                        { label: 'Tiền hàng', value: subtotal },
                        { label: 'Thuế GTGT', value: taxAmount }
                      ]}
                      total={{ label: 'Tổng cộng', value: totalAmount }}
                    />
                  </div>
                </div>
              }
            />
            {cellErrorLines.length > 0 && (
              <div className='border-border-subtle flex flex-col gap-1 border-t px-[18px] py-2' role='alert'>
                {cellErrorLines.map((line) => (
                  <span key={line.key} className='sb-field__error'>
                    <Icon name='exclamation-circle' size={12} />
                    {line.text}
                  </span>
                ))}
              </div>
            )}
          </div>
        </div>

        {formError && <Alert tone='danger' title={formError} />}
      </div>
    </Dialog>
  )
}

export default PurchaseOrderCreateModal
