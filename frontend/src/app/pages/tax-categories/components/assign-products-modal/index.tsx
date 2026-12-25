import { useEffect, useState } from 'react'
import {
  Alert,
  Button,
  DataTable,
  Dialog,
  Field,
  SearchInput,
  StateView,
  Tag,
  type DataColumn
} from '@/shared/design-system'
import productService from '@/shared/services/product.service'
import { getErrorMessage } from '@/shared/utils/error.util'
import type { ProductSummary } from '@/shared/types/product.type'
import type { TaxCategory } from '@/shared/types/tax-category.type'
import { formatTaxRate } from '../../tax-category.util'

interface AssignProductsModalProps {
  open: boolean
  category: TaxCategory | null
  onCancel: () => void
  onSubmit: (productIds: number[]) => Promise<boolean>
}

type RowKey = string | number

const COLUMNS: DataColumn<ProductSummary>[] = [
  {
    key: 'name',
    title: 'Sản phẩm',
    render: (product) => (
      <span className='min-w-0 truncate'>
        <span className='text-text-strong'>{product.name}</span>{' '}
        <span className='text-text-muted text-xs'>({product.unit})</span>
      </span>
    )
  },
  {
    key: 'taxName',
    title: 'Thuế hiện tại',
    width: 150,
    align: 'right',
    render: (product) => (product.taxName ? <Tag>{product.taxName}</Tag> : <Tag tone='warning'>Chưa gán thuế</Tag>)
  }
]

const AssignProductsModal = ({ open, category, onCancel, onSubmit }: AssignProductsModalProps) => {
  const [products, setProducts] = useState<ProductSummary[]>([])
  const [search, setSearch] = useState('')
  // Giữ cả thông tin sản phẩm đã chọn để hiện thẻ chọn khi kết quả tìm kiếm không còn chứa sản phẩm đó
  const [selected, setSelected] = useState<ProductSummary[]>([])
  const [isLoading, setIsLoading] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const selectedIds = selected.map((product) => product.productId)

  // Mở modal thì bắt đầu lại từ đầu, tránh dính lựa chọn của lần trước
  useEffect(() => {
    if (!open) return
    setSelected([])
    setSearch('')
    setLoadError(null)
  }, [open, category?.id])

  // Tìm sản phẩm phía server, chờ người dùng ngừng gõ 350ms rồi mới gọi API
  useEffect(() => {
    if (!open) return
    let isCancelled = false
    setIsLoading(true)
    setLoadError(null)

    const timer = window.setTimeout(
      async () => {
        try {
          const response = await productService.getList(0, 100, search.trim() || undefined)
          if (!isCancelled) setProducts(response.data.data.content)
        } catch (error) {
          if (!isCancelled) setLoadError(getErrorMessage(error))
        } finally {
          if (!isCancelled) setIsLoading(false)
        }
      },
      search ? 350 : 0
    )

    return () => {
      isCancelled = true
      window.clearTimeout(timer)
    }
  }, [open, search])

  // Bảng chỉ biết các dòng đang hiện: giữ nguyên lựa chọn ngoài kết quả tìm kiếm, theo đúng thứ tự đã chọn
  const handleSelectChange = (keys: RowKey[]) => {
    const visibleIds = new Set(products.map((product) => product.productId))
    setSelected((current) => {
      const kept = current.filter((product) => !visibleIds.has(product.productId) || keys.includes(product.productId))
      const keptIds = new Set(kept.map((product) => product.productId))
      const added = products.filter((product) => keys.includes(product.productId) && !keptIds.has(product.productId))
      return [...kept, ...added]
    })
  }

  const removeSelected = (productId: number) =>
    setSelected((current) => current.filter((product) => product.productId !== productId))

  const handleSubmit = async () => {
    if (selectedIds.length === 0) return
    setIsSubmitting(true)
    try {
      const isSaved = await onSubmit(selectedIds)
      if (isSaved) onCancel()
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <Dialog
      open={open}
      size='md'
      icon='tags'
      title='Gán thuế cho sản phẩm'
      description='Chọn các sản phẩm sẽ dùng mức thuế này'
      onClose={isSubmitting ? undefined : onCancel}
      footer={
        <>
          <Button variant='secondary' onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button
            variant='primary'
            loading={isSubmitting}
            disabled={selectedIds.length === 0 || Boolean(loadError)}
            onClick={handleSubmit}
          >
            Gán cho {selectedIds.length > 0 ? `${selectedIds.length} sản phẩm` : 'sản phẩm'}
          </Button>
        </>
      }
    >
      <div className='flex flex-col gap-4'>
        {category && (
          <Alert
            tone='success'
            title={
              <span>
                Mức thuế áp dụng: <strong>{category.name}</strong> ({formatTaxRate(category.rate)}%)
              </span>
            }
          >
            Sản phẩm sau khi gán sẽ dùng thuế suất này khi bán hàng. Sản phẩm đã gán mức thuế khác sẽ được thay thế.
          </Alert>
        )}

        <Field label='Sản phẩm cần áp dụng' htmlFor='assign-products-search'>
          <SearchInput
            id='assign-products-search'
            value={search}
            onChange={setSearch}
            placeholder='Tìm theo tên sản phẩm...'
            autoComplete='off'
            data-autofocus
          />
        </Field>

        {selected.length > 0 && (
          <div className='flex flex-wrap items-center gap-1.5'>
            {selected.map((product) => (
              <Tag key={product.productId} onRemove={() => removeSelected(product.productId)}>
                {product.name}
              </Tag>
            ))}
            <Button size='sm' variant='link' onClick={() => setSelected([])}>
              Bỏ chọn tất cả
            </Button>
          </div>
        )}

        {loadError ? (
          <Alert tone='danger' title='Không tải được danh sách sản phẩm'>
            {loadError}
          </Alert>
        ) : (
          <div className='border-border-subtle rounded-control overflow-hidden border'>
            <DataTable<ProductSummary>
              rowKey='productId'
              columns={COLUMNS}
              rows={products}
              loading={isLoading}
              loadingRows={4}
              compact
              selectable
              selected={selectedIds}
              onSelectChange={handleSelectChange}
              maxHeight={320}
              empty={<StateView compact kind='no-results' title='Không tìm thấy sản phẩm phù hợp' />}
            />
          </div>
        )}

        <div className='border-border-default bg-surface-subtle rounded-control border border-dashed px-3 py-2.5'>
          <span className='text-text-muted text-xs'>
            Đã chọn <strong className='text-text-body'>{selectedIds.length}</strong> sản phẩm
            {selectedIds.length === 0 && ' – chọn ít nhất một sản phẩm để tiếp tục'}
          </span>
        </div>
      </div>
    </Dialog>
  )
}

export default AssignProductsModal
