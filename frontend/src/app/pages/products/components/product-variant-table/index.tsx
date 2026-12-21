import { DataTable, Money, StateView, type DataColumn } from '@/shared/design-system'
import type { ProductVariant } from '@/shared/types/product.type'
import { formatStock, getAttributeEntries, getStockTone } from '../../product.util'

// Thuộc tính hiển thị dạng thẻ gọn "nhãn: giá trị"; giá trị dài (Thành phần...) cắt 2 dòng, xem đầy đủ khi rê chuột
const VariantAttributes = ({ attributes }: { attributes: ProductVariant['attributes'] }) => {
  const entries = getAttributeEntries(attributes)
  if (entries.length === 0) return <span className='text-text-muted'>Chưa có thuộc tính</span>
  return (
    <div className='flex flex-wrap gap-1'>
      {entries.map(({ label, value }) => (
        <span
          key={label}
          title={`${label}: ${value}`}
          className='border-border-default bg-surface-subtle text-text-secondary rounded-control inline-flex max-w-full min-w-0 items-baseline gap-1 border px-1.5 py-0.5 text-xs leading-4'
        >
          <span className='text-text-muted shrink-0 font-medium'>{label}:</span>
          <span className='line-clamp-2 min-w-0'>{value}</span>
        </span>
      ))}
    </div>
  )
}

const columns: DataColumn<ProductVariant>[] = [
  {
    key: 'variantName',
    title: 'Biến thể',
    render: (variant) => <div className='sb-table__primary'>{variant.variantName}</div>
  },
  {
    key: 'attributes',
    title: 'Thuộc tính',
    width: 320,
    render: (variant) => <VariantAttributes attributes={variant.attributes} />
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
    key: 'minimumStock',
    title: 'Tồn tối thiểu',
    width: 110,
    align: 'num',
    render: (variant) => <span className='sb-num text-text-secondary'>{formatStock(variant.minimumStock)}</span>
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

/** Bảng biến thể của một sản phẩm (trang chi tiết) */
const ProductVariantTable = ({ variants }: { variants: ProductVariant[] }) => (
  <DataTable<ProductVariant>
    layout='fit'
    compact
    rowKey='productVariantId'
    columns={columns}
    rows={variants}
    empty={<StateView compact kind='empty' title='Sản phẩm chưa có biến thể' />}
  />
)

export default ProductVariantTable
