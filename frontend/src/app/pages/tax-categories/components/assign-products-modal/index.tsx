import { useEffect, useState } from 'react'
import { Alert, Button, Flex, Modal, Select, Spin, Tag, Typography } from 'antd'
import { SearchOutlined, TagsOutlined } from '@ant-design/icons'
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

const AssignProductsModal = ({ open, category, onCancel, onSubmit }: AssignProductsModalProps) => {
  const [products, setProducts] = useState<ProductSummary[]>([])
  const [search, setSearch] = useState('')
  const [selectedIds, setSelectedIds] = useState<number[]>([])
  const [isLoading, setIsLoading] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)

  // Mở modal thì bắt đầu lại từ đầu, tránh dính lựa chọn của lần trước
  useEffect(() => {
    if (!open) return
    setSelectedIds([])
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
    <Modal
      open={open}
      onCancel={onCancel}
      width={620}
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-9 rounded-xl bg-blue-50 text-blue-600'>
            <TagsOutlined />
          </Flex>
          <div>
            <div className='text-base font-semibold'>Gán thuế cho sản phẩm</div>
            <div className='text-xs font-normal text-slate-500'>Chọn các sản phẩm sẽ dùng mức thuế này</div>
          </div>
        </Flex>
      }
      maskClosable={!isSubmitting}
      footer={
        <Flex justify='flex-end' gap={8}>
          <Button onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button
            type='primary'
            loading={isSubmitting}
            disabled={selectedIds.length === 0 || Boolean(loadError)}
            onClick={handleSubmit}
          >
            Gán cho {selectedIds.length > 0 ? `${selectedIds.length} sản phẩm` : 'sản phẩm'}
          </Button>
        </Flex>
      }
    >
      <div className='mt-4 flex flex-col gap-4'>
        {category && (
          <Alert
            type='success'
            showIcon
            message={
              <span>
                Mức thuế áp dụng: <strong>{category.name}</strong> ({formatTaxRate(category.rate)}%)
              </span>
            }
            description='Sản phẩm sau khi gán sẽ dùng thuế suất này khi bán hàng. Sản phẩm đã gán mức thuế khác sẽ được thay thế.'
          />
        )}

        <div>
          <div className='mb-1.5 text-sm font-medium text-slate-700'>Sản phẩm cần áp dụng</div>
          <Select
            mode='multiple'
            value={selectedIds}
            onChange={(values: number[]) => setSelectedIds(values)}
            showSearch
            filterOption={false}
            onSearch={setSearch}
            placeholder='Tìm theo tên sản phẩm...'
            className='w-full'
            size='large'
            allowClear
            notFoundContent={
              isLoading ? (
                <Flex justify='center' className='py-3'>
                  <Spin size='small' />
                </Flex>
              ) : (
                <span className='text-slate-400'>Không tìm thấy sản phẩm phù hợp</span>
              )
            }
            options={products.map((product) => ({
              value: product.productId,
              label: (
                <Flex align='center' justify='space-between' gap={12}>
                  <span className='min-w-0 truncate'>
                    {product.name} <span className='text-xs text-slate-400'>({product.unit})</span>
                  </span>
                  {product.taxName ? (
                    <Tag className='!mr-0 shrink-0 text-[11px]'>{product.taxName}</Tag>
                  ) : (
                    <Tag className='!mr-0 shrink-0 text-[11px]' color='orange'>
                      Chưa gán thuế
                    </Tag>
                  )}
                </Flex>
              )
            }))}
            suffixIcon={isLoading ? <Spin size='small' /> : <SearchOutlined />}
          />
          <div className='mt-1.5 text-xs text-slate-400'>
            Tìm kiếm trực tiếp trên máy chủ, hiển thị tối đa 100 sản phẩm phù hợp.
          </div>
        </div>

        {loadError && (
          <Alert type='error' showIcon message='Không tải được danh sách sản phẩm' description={loadError} />
        )}

        <div className='rounded-xl border border-dashed border-slate-200 bg-slate-50/70 px-3 py-2.5'>
          <Typography.Text className='text-xs text-slate-500'>
            Đã chọn <strong className='text-slate-700'>{selectedIds.length}</strong> sản phẩm
            {selectedIds.length === 0 && ' – chọn ít nhất một sản phẩm để tiếp tục'}
          </Typography.Text>
        </div>
      </div>
    </Modal>
  )
}

export default AssignProductsModal
