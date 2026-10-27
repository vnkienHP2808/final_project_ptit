import { useEffect, useState } from 'react'
import { Alert, Button, Descriptions, Empty, Flex, Input, Modal, Spin, Tag, Typography } from 'antd'
import { BarcodeOutlined, SearchOutlined } from '@ant-design/icons'
import productService from '@/shared/services/product.service'
import type { VariantPos } from '@/shared/types/product.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { formatCurrency } from '@/shared/utils/number.util'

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
    <Modal
      open={open}
      onCancel={onCancel}
      footer={
        <Flex justify='flex-end'>
          <Button onClick={onCancel}>Đóng</Button>
        </Flex>
      }
      width={560}
      title={
        <Flex align='center' gap={8}>
          <BarcodeOutlined className='text-orange-500' />
          <span>Tra cứu sản phẩm theo barcode</span>
        </Flex>
      }
    >
      <div className='mt-4 flex flex-col gap-4'>
        <Input.Search
          autoFocus
          allowClear
          value={keyword}
          onChange={(event) => setKeyword(event.target.value)}
          onSearch={handleSearch}
          enterButton={
            <Button type='primary' icon={<SearchOutlined />}>
              Tìm
            </Button>
          }
          placeholder='Quét hoặc nhập mã vạch, VD: 8934687450012'
          loading={isLoading}
        />

        {error && <Alert type='error' showIcon message={error} />}

        {isLoading ? (
          <Flex justify='center' className='py-10'>
            <Spin />
          </Flex>
        ) : result ? (
          <div className='rounded-xl border border-slate-200 bg-slate-50/60 p-4'>
            <Flex align='center' justify='space-between' gap={8} wrap>
              <Typography.Title level={5} className='!mb-0'>
                {result.variantName}
              </Typography.Title>
              <Tag color='orange'>POS</Tag>
            </Flex>
            <Descriptions column={1} size='small' className='mt-3'>
              <Descriptions.Item label='SKU'>{result.sku}</Descriptions.Item>
              <Descriptions.Item label='Barcode'>{result.barcode || '—'}</Descriptions.Item>
              <Descriptions.Item label='Đơn vị'>{result.unit}</Descriptions.Item>
              <Descriptions.Item label='Giá bán'>
                <span className='font-semibold text-emerald-600'>{formatCurrency(Number(result.salePrice))}</span>
              </Descriptions.Item>
              <Descriptions.Item label='VAT'>
                {result.taxRate === null || result.taxRate === undefined ? '—' : `${Number(result.taxRate)}%`}
              </Descriptions.Item>
              <Descriptions.Item label='Chiết khấu tối đa'>
                {result.maxDiscountRate === null || result.maxDiscountRate === undefined
                  ? 'Không giới hạn'
                  : `${Number(result.maxDiscountRate)}%`}
              </Descriptions.Item>
            </Descriptions>
          </div>
        ) : (
          !error && (
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description='Quét barcode để xem nhanh giá bán, VAT và trần chiết khấu'
            />
          )
        )}
      </div>
    </Modal>
  )
}

export default ProductPosLookupModal
