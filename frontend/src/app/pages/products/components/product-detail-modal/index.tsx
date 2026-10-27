import { Card, Descriptions, Empty, Flex, Image, Modal, Table, Tag, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { PictureOutlined } from '@ant-design/icons'
import type { ProductDetail, ProductVariant } from '@/shared/types/product.type'
import { formatAttributes, formatFileSize, formatStock, formatTaxRate, getStockTone } from '../../product.util'

interface ProductDetailModalProps {
  product: ProductDetail | null
  onCancel: () => void
}

const variantColumns: ColumnsType<ProductVariant> = [
  {
    title: 'SKU / Barcode',
    key: 'sku',
    render: (_, variant) => (
      <div>
        <Typography.Text strong>{variant.sku}</Typography.Text>
        <div className='text-xs text-slate-500'>{variant.barcode || 'Chưa có barcode'}</div>
      </div>
    )
  },
  {
    title: 'Biến thể',
    key: 'variantName',
    render: (_, variant) => (
      <div>
        <div className='text-sm text-slate-700'>{variant.variantName}</div>
        <div className='text-xs text-slate-400'>{formatAttributes(variant.attributes)}</div>
      </div>
    )
  },
  {
    title: 'Giá vốn',
    dataIndex: 'costPrice',
    key: 'costPrice',
    width: 120,
    align: 'right',
    render: (value: number) => `${formatStock(value)} đ`
  },
  {
    title: 'Giá bán',
    dataIndex: 'salePrice',
    key: 'salePrice',
    width: 120,
    align: 'right',
    render: (value: number) => <span className='font-medium text-emerald-600'>{formatStock(value)} đ</span>
  },
  {
    title: 'Tồn kho',
    key: 'stockQuantity',
    width: 110,
    align: 'right',
    render: (_, variant) => (
      <span className={`font-semibold ${getStockTone(variant.stockQuantity)}`}>
        {formatStock(variant.stockQuantity)} {variant.unit}
      </span>
    )
  }
]

const ProductDetailModal = ({ product, onCancel }: ProductDetailModalProps) => {
  const summary = product?.productSumary
  const images = product?.images ?? []

  return (
    <Modal
      open={Boolean(product)}
      onCancel={onCancel}
      footer={null}
      width={920}
      title={
        <Flex align='center' gap={8}>
          <PictureOutlined className='text-orange-500' />
          <span>Chi tiết sản phẩm</span>
        </Flex>
      }
    >
      {product && summary ? (
        <div className='mt-4 flex flex-col gap-4'>
          <Card size='small' className='!rounded-xl !border-slate-200'>
            <Descriptions column={{ xs: 1, sm: 2 }} size='small'>
              <Descriptions.Item label='Tên sản phẩm'>{summary.name}</Descriptions.Item>
              <Descriptions.Item label='Đơn vị tính'>{summary.unit}</Descriptions.Item>
              <Descriptions.Item label='Nhóm sản phẩm'>{summary.categoryName || 'Chưa phân nhóm'}</Descriptions.Item>
              <Descriptions.Item label='Mức VAT'>
                {summary.taxName || '—'} ({formatTaxRate(summary.taxRate)})
              </Descriptions.Item>
              <Descriptions.Item label='Số biến thể'>{summary.totalVariant ?? 0}</Descriptions.Item>
              <Descriptions.Item label='Tổng tồn kho'>{formatStock(summary.totalQuantity)}</Descriptions.Item>
              <Descriptions.Item label='Mô tả' span={2}>
                {summary.description || 'Chưa có mô tả'}
              </Descriptions.Item>
            </Descriptions>
          </Card>

          <Card size='small' title={`Hình ảnh (${images.length})`} className='!rounded-xl !border-slate-200'>
            {images.length === 0 ? (
              <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description='Sản phẩm chưa có hình ảnh' />
            ) : (
              <Image.PreviewGroup>
                <Flex gap={12} wrap>
                  {images.map((image) => (
                    <div key={image.id} className='relative'>
                      <Image
                        src={image.url}
                        alt={image.fileName}
                        width={120}
                        height={120}
                        className='rounded-xl border border-slate-200 object-cover'
                      />
                      {image.isPrimary && (
                        <Tag color='orange' className='!absolute top-1 left-1 !mr-0'>
                          Đại diện
                        </Tag>
                      )}
                      <div className='mt-1 max-w-[120px] truncate text-center text-xs text-slate-400'>
                        {formatFileSize(image.fileSize)}
                      </div>
                    </div>
                  ))}
                </Flex>
              </Image.PreviewGroup>
            )}
          </Card>

          <Card
            size='small'
            title={`Biến thể (${product.productVariantSumaries.length})`}
            className='!rounded-xl !border-slate-200'
          >
            <Table<ProductVariant>
              rowKey='productVariantId'
              columns={variantColumns}
              dataSource={product.productVariantSumaries}
              size='small'
              pagination={false}
              scroll={{ x: 720 }}
            />
          </Card>
        </div>
      ) : null}
    </Modal>
  )
}

export default ProductDetailModal
