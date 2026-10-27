import { useEffect, useState } from 'react'
import {
  Alert,
  Button,
  DatePicker,
  Flex,
  Input,
  InputNumber,
  Modal,
  Select,
  Switch,
  Table,
  Tag,
  Typography
} from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { DeleteOutlined, PlusOutlined, ShoppingCartOutlined } from '@ant-design/icons'
import dayjs, { type Dayjs } from 'dayjs'
import FormField from '@/shared/components/form-field'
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
import { formatCurrency } from '@/shared/utils/number.util'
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

// Dựng lại dòng hàng từ chi tiết phiếu nháp. API chi tiết chỉ trả variantId/SKU
// nên biến thể được hiển thị cố định; muốn đổi hàng thì xóa dòng và thêm dòng mới.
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
  sku: item.sku
})

const isRowEmpty = (row: ImportRow) =>
  !row.productId && !row.variantId && row.quantity === null && row.unitCost === null

// Giữ tối đa 3 chữ số thập phân nhưng không ép hiển thị ".000" trong ô nhập
const normalizeQuantity = (value: number | null) => (value === null ? null : Math.round(value * 1000) / 1000)
// Đơn giá nhập tối đa 2 chữ số thập phân, không ép hiển thị ".00"
const normalizeUnitCost = (value: number | null) => (value === null ? null : Math.round(value * 100) / 100)

const PurchaseOrderCreateModal = ({ open, editOrder, onCancel, onSubmit }: PurchaseOrderCreateModalProps) => {
  const isEditMode = Boolean(editOrder)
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

  // Mỗi lần mở lại thì làm mới form; nếu đang sửa thì nạp sẵn dữ liệu phiếu nháp
  useEffect(() => {
    if (!open) return
    setSupplierId(undefined)
    setFormError(null)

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

  const handleRemoveRow = (key: string) => {
    setRows((current) => (current.length === 1 ? current : current.filter((row) => row.key !== key)))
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

  const handleSubmit = async () => {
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
          supplierId,
          date: date ? date.format('YYYY-MM-DD') : undefined,
          supplierInvoiceNo: supplierInvoiceNo.trim(),
          note: note.trim(),
          items
        }
      : {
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

  const columns: ColumnsType<ImportRow> = [
    {
      title: 'Sản phẩm',
      key: 'product',
      width: 220,
      render: (_, row) =>
        row.isExisting ? (
          <div className='min-w-0'>
            <Typography.Text strong className='text-slate-800'>
              {row.sku}
            </Typography.Text>
            <div className='text-xs text-slate-500'>Biến thể hiện tại</div>
          </div>
        ) : (
          <ProductSelect
            value={row.productId}
            onChange={(value, product) => {
              void handleProductChange(row.key, value, product)
            }}
            placeholder='Tìm sản phẩm'
            className='w-full'
          />
        )
    },
    {
      title: 'Biến thể',
      key: 'variant',
      width: 210,
      render: (_, row) =>
        row.isExisting ? (
          <Tag className='!mr-0' color='default'>
            Giữ nguyên
          </Tag>
        ) : (
          <Select<number | undefined>
            value={row.variantId}
            onChange={(value) => handleVariantChange(row.key, value)}
            placeholder={
              row.isVariantLoading ? 'Đang tải biến thể...' : row.productId ? 'Chọn biến thể' : 'Chọn sản phẩm trước'
            }
            loading={row.isVariantLoading}
            disabled={!row.productId}
            showSearch
            optionFilterProp='label'
            options={row.variants.map((variant) => ({
              value: variant.productVariantId,
              label: `${variant.variantName} · ${variant.sku}`
            }))}
            className='w-full'
          />
        )
    },
    {
      title: 'Đơn vị',
      key: 'unit',
      width: 80,
      align: 'center',
      render: (_, row) => {
        const variant = row.variants.find((item) => item.productVariantId === row.variantId)
        const unit = variant?.unit || row.product?.unit
        return unit ? <span className='text-slate-600'>{unit}</span> : <span className='text-slate-400'>—</span>
      }
    },
    {
      title: 'Số lượng',
      key: 'quantity',
      width: 110,
      render: (_, row) => (
        <InputNumber
          value={row.quantity}
          onChange={(value) => updateRow(row.key, { quantity: normalizeQuantity(value) })}
          min={0}
          step={1}
          placeholder='0'
          className='!w-full'
        />
      )
    },
    {
      title: 'Đơn giá nhập',
      key: 'unitCost',
      width: 140,
      render: (_, row) => (
        <InputNumber
          value={row.unitCost}
          onChange={(value) => updateRow(row.key, { unitCost: normalizeUnitCost(value) })}
          min={0}
          step={1}
          addonAfter='đ'
          placeholder='0'
          className='!w-full'
        />
      )
    },
    {
      title: 'VAT',
      key: 'taxCategoryId',
      width: 150,
      render: (_, row) => (
        <Select<number | undefined>
          value={row.taxCategoryId}
          onChange={(value) => updateRow(row.key, { taxCategoryId: value })}
          options={taxOptions}
          loading={isTaxLoading}
          placeholder='Chọn VAT'
          className='w-full'
        />
      )
    },
    {
      title: 'Thành tiền',
      key: 'lineTotal',
      width: 130,
      align: 'right',
      render: (_, row) => <span className='font-medium text-slate-700'>{formatCurrency(getRowTotal(row))}</span>
    },
    {
      title: '',
      key: 'remove',
      width: 56,
      align: 'center',
      fixed: 'right',
      render: (_, row) => (
        <Button
          type='text'
          danger
          icon={<DeleteOutlined />}
          onClick={() => handleRemoveRow(row.key)}
          disabled={rows.length === 1 || isSubmitting}
          aria-label='Xóa dòng hàng'
        />
      )
    }
  ]

  return (
    <Modal
      open={open}
      onCancel={onCancel}
      width={1160}
      maskClosable={!isSubmitting}
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-9 rounded-xl bg-emerald-50 text-emerald-600'>
            <ShoppingCartOutlined />
          </Flex>
          <div>
            <div className='text-base font-semibold'>{isEditMode ? 'Cập nhật phiếu nhập' : 'Lập phiếu nhập hàng'}</div>
            <div className='text-xs font-normal text-slate-500'>
              {isEditMode
                ? `Chỉ phiếu nháp mới được sửa · ${editOrder?.code ?? ''}`
                : 'Chọn nhà cung cấp, thêm từng dòng hàng và chốt phiếu để tăng tồn kho.'}
            </div>
          </div>
        </Flex>
      }
      footer={
        <Flex justify='flex-end' gap={8}>
          <Button onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button type='primary' loading={isSubmitting} onClick={handleSubmit}>
            {isEditMode ? 'Lưu thay đổi' : draft ? 'Lưu nháp' : 'Tạo phiếu nhập'}
          </Button>
        </Flex>
      }
    >
      <div className='mt-4 flex flex-col gap-4'>
        <div className='grid grid-cols-1 gap-4 sm:grid-cols-2'>
          <FormField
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
          </FormField>

          <FormField label='Ngày nhập' hint='Không được chọn ngày trong tương lai.'>
            <DatePicker
              value={date}
              onChange={(value) => setDate(value)}
              format='DD/MM/YYYY'
              className='!w-full'
              disabledDate={(current) => Boolean(current && current.isAfter(dayjs().endOf('day')))}
            />
          </FormField>

          <FormField label='Số hóa đơn NCC' hint='Tối đa 100 ký tự, nên nhập theo TT78/2021.'>
            <Input
              value={supplierInvoiceNo}
              onChange={(event) => setSupplierInvoiceNo(event.target.value)}
              maxLength={100}
              placeholder='Ví dụ: 0001234'
            />
          </FormField>

          {isEditMode ? (
            <div className='flex flex-col justify-center gap-1.5'>
              <Flex align='center' gap={10}>
                <Tag className='!mr-0' color='default'>
                  Nháp
                </Tag>
                <span className='text-sm font-medium text-slate-700'>Phiếu đang chờ chốt</span>
              </Flex>
              <span className='text-xs text-slate-400'>
                Chỉ sửa được khi phiếu còn nháp. Sau khi chốt, tồn kho và công nợ sẽ được cập nhật.
              </span>
            </div>
          ) : (
            <div className='flex flex-col justify-center gap-1.5'>
              <Flex align='center' gap={10}>
                <Switch checked={draft} onChange={setDraft} />
                <span className='text-sm font-medium text-slate-700'>Lưu nháp</span>
              </Flex>
              <span className='text-xs text-slate-400'>
                {draft
                  ? 'Phiếu nháp không cập nhật tồn kho và công nợ nhà cung cấp.'
                  : 'Phiếu sẽ được chốt ngay, tăng tồn kho và ghi công nợ nhà cung cấp.'}
              </span>
            </div>
          )}
        </div>

        <FormField label='Ghi chú' hint='Tối đa 500 ký tự.'>
          <Input.TextArea
            value={note}
            onChange={(event) => setNote(event.target.value)}
            rows={2}
            maxLength={500}
            showCount
            placeholder='Ghi chú cho phiếu nhập (không bắt buộc)'
          />
        </FormField>

        <div className='flex flex-col gap-2'>
          <Flex align='center' justify='space-between' gap={8} wrap>
            <Typography.Text strong>Danh sách hàng nhập</Typography.Text>
            <Button icon={<PlusOutlined />} onClick={handleAddRow} disabled={isSubmitting}>
              Thêm dòng
            </Button>
          </Flex>

          <Table<ImportRow>
            rowKey='key'
            columns={columns}
            dataSource={rows}
            pagination={false}
            size='small'
            scroll={{ x: 1096 }}
          />
        </div>

        <Flex
          justify='space-between'
          align='center'
          gap={24}
          wrap
          className='rounded-xl border border-slate-200 bg-slate-50/80 p-4'
        >
          <div className='flex min-w-[220px] flex-1 flex-col gap-1'>
            <Typography.Text strong>Tổng kết phiếu nhập</Typography.Text>
            <span className='text-sm text-slate-600'>
              {activeRows.length} dòng hàng · {formatPurchaseQuantity(totalQuantity)} sản phẩm
            </span>
            <span className='text-xs text-slate-500'>
              Tiền hàng và thuế GTGT được tính tự động theo từng dòng hàng.
            </span>
          </div>

          <div className='w-full max-w-xs shrink-0'>
            <Flex justify='space-between' className='text-sm text-slate-600'>
              <span>Tiền hàng</span>
              <span>{formatCurrency(subtotal)}</span>
            </Flex>
            <Flex justify='space-between' className='mt-1 text-sm text-slate-600'>
              <span>Thuế GTGT</span>
              <span>{formatCurrency(taxAmount)}</span>
            </Flex>
            <Flex justify='space-between' className='mt-2 border-t border-slate-200 pt-2'>
              <Typography.Text strong>Tổng cộng</Typography.Text>
              <Typography.Text strong className='text-emerald-600'>
                {formatCurrency(totalAmount)}
              </Typography.Text>
            </Flex>
          </div>
        </Flex>

        {formError && <Alert type='error' showIcon message={formError} />}
      </div>
    </Modal>
  )
}

export default PurchaseOrderCreateModal
