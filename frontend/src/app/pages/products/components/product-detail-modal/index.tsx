import {
  Card,
  DataTable,
  DescriptionList,
  Dialog,
  ImagePreview,
  Money,
  StateView,
  Tag,
  type DataColumn,
  type PreviewImage
} from '@/shared/design-system'
import type { ProductDetail, ProductImage, ProductVariant } from '@/shared/types/product.type'
import { formatAttributes, formatFileSize, formatStock, formatTaxRate, getStockTone } from '../../product.util'

interface ProductDetailModalProps {
  product: ProductDetail | null
  onCancel: () => void
}

const variantColumns: DataColumn<ProductVariant>[] = [
  {
    key: 'variantName',
    title: 'Biến thể',
    render: (variant) => (
      <div className='min-w-0'>
        <div className='sb-table__primary'>{variant.variantName}</div>
        <div className='sb-table__secondary'>{formatAttributes(variant.attributes)}</div>
      </div>
    )
  },
  {
    key: 'sku',
    title: 'SKU',
    width: 130,
    render: (variant) => <span className='sb-mono'>{variant.sku}</span>
  },
  {
    key: 'barcode',
    title: 'Mã vạch',
    width: 150,
    render: (variant) =>
      variant.barcode ? (
        <span className='sb-mono'>{variant.barcode}</span>
      ) : (
        <span className='text-text-muted'>Chưa có barcode</span>
      )
  },
  {
    key: 'costPrice',
    title: 'Giá vốn',
    width: 120,
    align: 'num',
    render: (variant) => <Money value={Number(variant.costPrice)} />
  },
  {
    key: 'salePrice',
    title: 'Giá bán',
    width: 120,
    align: 'num',
    render: (variant) => <Money value={Number(variant.salePrice)} strong />
  },
  {
    key: 'stockQuantity',
    title: 'Tồn kho',
    width: 110,
    align: 'num',
    render: (variant) => (
      <span className={`font-semibold ${getStockTone(variant.stockQuantity)}`}>
        {formatStock(variant.stockQuantity)} <span className='text-text-muted text-xs font-normal'>{variant.unit}</span>
      </span>
    )
  }
]

const toPreview = (image: ProductImage): PreviewImage => ({ src: image.url, alt: image.fileName })

// Đưa ảnh được bấm lên đầu nhưng giữ thứ tự vòng, để ← → trong lớp xem lớn đi qua đủ các ảnh
const rotateFrom = (images: ProductImage[], index: number) =>
  [...images.slice(index), ...images.slice(0, index)].map(toPreview)

const ProductDetailModal = ({ product, onCancel }: ProductDetailModalProps) => {
  const summary = product?.productSumary
  const images = product?.images ?? []
  const primaryIndex = Math.max(
    0,
    images.findIndex((image) => image.isPrimary)
  )

  return (
    <Dialog open={Boolean(product && summary)} size='xl' icon='picture' title='Chi tiết sản phẩm' onClose={onCancel}>
      {product && summary ? (
        <div className='flex flex-col gap-4'>
          <div className='grid grid-cols-1 items-start gap-4 lg:grid-cols-[minmax(0,1fr)_280px]'>
            <Card title='Thông tin chung' icon='file-text'>
              <div className='flex gap-5'>
                <ImagePreview images={rotateFrom(images, primaryIndex)} size={96} />
                <div className='flex min-w-0 flex-1 flex-col gap-4'>
                  <DescriptionList
                    layout='stacked'
                    items={[
                      { label: 'Tên sản phẩm', value: summary.name },
                      { label: 'Đơn vị tính', value: summary.unit },
                      { label: 'Nhóm sản phẩm', value: summary.categoryName || 'Chưa phân nhóm' },
                      {
                        label: 'Mức VAT',
                        value: (
                          <span className='inline-flex items-center gap-1.5'>
                            <Tag tone='info'>{formatTaxRate(summary.taxRate)}</Tag>
                            {summary.taxName || '—'}
                          </span>
                        )
                      },
                      { label: 'Số biến thể', value: <span className='sb-num'>{summary.totalVariant ?? 0}</span> }
                    ]}
                  />
                  <p className='text-text-secondary text-sm'>{summary.description || 'Chưa có mô tả'}</p>
                </div>
              </div>
            </Card>

            <Card title='Tổng tồn kho' icon='inbox'>
              <div className={`sb-stat__value ${getStockTone(summary.totalQuantity)}`}>
                {formatStock(summary.totalQuantity)}
                <span className='sb-stat__unit'>{summary.unit}</span>
              </div>
            </Card>
          </div>

          <Card title={`Hình ảnh (${images.length})`} icon='picture'>
            {images.length === 0 ? (
              <StateView compact kind='empty' icon='picture' title='Sản phẩm chưa có hình ảnh' />
            ) : (
              <ul className='flex flex-wrap gap-3'>
                {images.map((image, index) => (
                  <li key={image.id} className='relative flex w-[120px] flex-col items-center gap-1'>
                    <ImagePreview images={rotateFrom(images, index)} size={120} />
                    {image.isPrimary && (
                      <Tag tone='attention' className='absolute top-1 left-1'>
                        Đại diện
                      </Tag>
                    )}
                    <span className='sb-num text-text-muted max-w-[120px] truncate text-xs'>
                      {formatFileSize(image.fileSize)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card flush title='Biến thể' subtitle={`${product.productVariantSumaries.length} biến thể`}>
            <DataTable<ProductVariant>
              compact
              rowKey='productVariantId'
              columns={variantColumns}
              rows={product.productVariantSumaries}
              empty={<StateView compact kind='empty' title='Sản phẩm chưa có biến thể' />}
            />
          </Card>
        </div>
      ) : null}
    </Dialog>
  )
}

export default ProductDetailModal
