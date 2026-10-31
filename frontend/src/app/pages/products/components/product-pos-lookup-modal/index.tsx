import { useEffect, useState } from 'react'
import { Alert, Button, DescriptionList, Dialog, Input, Money, StateView, Tag } from '@/shared/design-system'
import productService from '@/shared/services/product.service'
import type { VariantPos } from '@/shared/types/product.type'
import { getErrorMessage } from '@/shared/utils/error.util'

interface ProductPosLookupModalProps {
  open: boolean
  onCancel: () => void
}

const ProductPosLookupModal = ({ open, onCancel }: ProductPosLookupModalProps) => {
  const [keyword, setKeyword] = useState('')
  const [result, setResult] = useState<VariantPos | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!open) return
    setKeyword('')
    setResult(null)
    setError(null)
  }, [open])

  const handleSearch = async (value: string) => {
    const keysearch = value.trim()
    if (!keysearch) {
      setError('Vui lòng nhập hoặc quét mã vạch')
      return
    }

    setIsLoading(true)
    setError(null)
    setResult(null)
    try {
      const response = await productService.getVariantPos(keysearch)
      setResult(response.data.data)
    } catch (searchError) {
      setError(getErrorMessage(searchError))
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <Dialog
      open={open}
      size='sm'
      icon='barcode'
      title='Tra cứu sản phẩm theo barcode'
      onClose={onCancel}
      footer={
        <Button variant='secondary' onClick={onCancel}>
          Đóng
        </Button>
      }
    >
      <div className='flex flex-col gap-4'>
        {/* Máy quét barcode gõ mã rồi gửi Enter, nên tìm khi submit form */}
        <form
          className='flex gap-2'
          onSubmit={(event) => {
            event.preventDefault()
            void handleSearch(keyword)
          }}
        >
          <Input
            className='flex-1'
            icon='barcode'
            aria-label='Mã vạch'
            data-autofocus
            value={keyword}
            onChange={(event) => setKeyword(event.target.value)}
            clearable
            onClear={() => setKeyword('')}
            placeholder='Quét hoặc nhập mã vạch, VD: 8934687450012'
          />
          <Button variant='primary' type='submit' icon='search' loading={isLoading}>
            Tìm
          </Button>
        </form>

        {error && <Alert tone='danger' title={error} />}

        {isLoading ? (
          <StateView compact kind='loading' />
        ) : result ? (
          <div className='rounded-card border-border-subtle bg-surface-subtle border p-4'>
            <div className='flex flex-wrap items-center justify-between gap-2'>
              <h3 className='text-text-strong text-base font-semibold'>{result.variantName}</h3>
              <Tag tone='attention'>POS</Tag>
            </div>
            <div className='mt-3'>
              <DescriptionList
                items={[
                  { label: 'SKU', value: <span className='sb-mono'>{result.sku}</span> },
                  { label: 'Barcode', value: result.barcode ? <span className='sb-mono'>{result.barcode}</span> : '—' },
                  { label: 'Đơn vị', value: result.unit },
                  { label: 'Giá bán', value: <Money value={Number(result.salePrice)} strong /> },
                  {
                    label: 'VAT',
                    value: result.taxRate === null || result.taxRate === undefined ? '—' : `${Number(result.taxRate)}%`
                  },
                  {
                    label: 'Chiết khấu tối đa',
                    value:
                      result.maxDiscountRate === null || result.maxDiscountRate === undefined
                        ? 'Không giới hạn'
                        : `${Number(result.maxDiscountRate)}%`
                  }
                ]}
              />
            </div>
          </div>
        ) : (
          !error && (
            <StateView
              compact
              kind='empty'
              icon='barcode'
              title='Quét barcode để xem nhanh giá bán, VAT và trần chiết khấu'
            />
          )
        )}
      </div>
    </Dialog>
  )
}

export default ProductPosLookupModal
