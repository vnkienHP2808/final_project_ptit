import { useEffect, useState } from 'react'
import { Alert, Button, DatePicker, Flex, Input, InputNumber, Modal, Select, Switch, Table, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { DeleteOutlined, PlusOutlined, ShoppingCartOutlined } from '@ant-design/icons'
import dayjs, { type Dayjs } from 'dayjs'
import FormField from '@/shared/components/form-field'
import productService from '@/shared/services/product.service'
import taxCategoryService from '@/shared/services/tax-category.service'
import type { ProductSummary, ProductVariant } from '@/shared/types/product.type'
import type { ImportProductRequest } from '@/shared/types/purchase-order.type'
import type { TaxCategory } from '@/shared/types/tax-category.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { formatCurrency } from '@/shared/utils/number.util'
import ProductSelect from '../product-select'
import SupplierSelect from '../supplier-select'

interface PurchaseOrderCreateModalProps {
  open: boolean
  onCancel: () => void
  onSubmit: (payload: ImportProductRequest) => Promise<boolean>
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

const isRowEmpty = (row: ImportRow) =>
  !row.productId && !row.variantId && row.quantity === null && row.unitCost === null

const PurchaseOrderCreateModal = ({ open, onCancel, onSubmit }: PurchaseOrderCreateModalProps) => {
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

  // Mỗi lần mở lại thì làm mới toàn bộ form để tránh dữ liệu của phiếu trước
  useEffect(() => {
    if (!open) return
    setSupplierId(undefined)
    setDate(dayjs())
    setSupplierInvoiceNo('')
    setNote('')
    setDraft(false)
    setRows([createEmptyRow()])
    setFormError(null)
  }, [open])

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
        // Mặc định chọn mức VAT 0% (nếu có) cho các dòng hàng mới
        const defaultTax = list.find((tax) => Number(tax.rate) === 0) ?? list[0]
        if (defaultTax) {
          setRows((current) =>
            current.map((row) => (row.taxCategoryId ? row : { ...row, taxCategoryId: defaultTax.id }))
          )
        }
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

  const taxOptions = taxCategories.map((tax) => ({
    value: tax.id,
    label: `${tax.name} (${Number(tax.rate)}%)`
  }))

  const handleSubmit = async () => {
    setFormError(null)

    if (!supplierId) {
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

    const payload: ImportProductRequest = {
      supplierId,
      date: date ? date.format('YYYY-MM-DD') : undefined,
      supplierInvoiceNo: supplierInvoiceNo.trim() || undefined,
      note: note.trim() || undefined,
      draft,
      items: activeRows.map((row) => ({
        variantId: row.variantId as number,
        quantity: row.quantity as number,
        unitCost: row.unitCost as number,
        taxCategoryId: row.taxCategoryId as number
      }))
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
      width: 240,
      render: (_, row) => (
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
      width: 230,
      render: (_, row) => (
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
      title: 'Số lượng',
      key: 'quantity',
      width: 120,
      render: (_, row) => (
        <InputNumber
          value={row.quantity}
          onChange={(value) => updateRow(row.key, { quantity: value })}
          min={0}
          precision={3}
          placeholder='0'
          className='!w-full'
        />
      )
    },
    {
      title: 'Đơn giá nhập',
      key: 'unitCost',
      width: 150,
      render: (_, row) => (
        <InputNumber
          value={row.unitCost}
          onChange={(value) => updateRow(row.key, { unitCost: value })}
          min={0}
          precision={2}
          addonAfter='đ'
          placeholder='0'
          className='!w-full'
        />
      )
    },
    {
      title: 'VAT',
      key: 'taxCategoryId',
      width: 160,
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
      width: 140,
      align: 'right',
      render: (_, row) => <span className='font-medium text-slate-700'>{formatCurrency(getRowTotal(row))}</span>
    },
    {
      title: '',
      key: 'remove',
      width: 56,
      align: 'center',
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
            <div className='text-base font-semibold'>Lập phiếu nhập hàng</div>
            <div className='text-xs font-normal text-slate-500'>
              Chọn nhà cung cấp, thêm từng dòng hàng và chốt phiếu để tăng tồn kho.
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
            {draft ? 'Lưu nháp' : 'Tạo phiếu nhập'}
          </Button>
        </Flex>
      }
    >
      <div className='mt-4 flex flex-col gap-4'>
        <div className='grid grid-cols-1 gap-4 sm:grid-cols-2'>
          <FormField label='Nhà cung cấp' required>
            <SupplierSelect
              value={supplierId}
              onChange={setSupplierId}
              placeholder='Chọn nhà cung cấp đang hợp tác'
              status={formError && !supplierId ? 'error' : undefined}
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
            scroll={{ x: 1100 }}
          />
        </div>

        <Flex justify='flex-end'>
          <div className='w-full max-w-sm rounded-xl bg-slate-50 p-4'>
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
