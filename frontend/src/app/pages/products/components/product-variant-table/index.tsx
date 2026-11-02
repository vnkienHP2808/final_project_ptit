import { DataTable, Money, StateView, type DataColumn } from '@/shared/design-system'
import type { ProductVariant } from '@/shared/types/product.type'
import { formatAttributes, formatStock, getStockTone } from '../../product.util'

const columns: DataColumn<ProductVariant>[] = [
  {
    key: 'variantName',
    title: 'Biến thể',
    render: (variant) => (
      <div className='min-w-0'>
        <div className='sb-table__primary'>{variant.variantName}</div>
        {/* Biến thể không có thuộc tính thì không in thêm dòng "—" */}
        {formatAttributes(variant.attributes) !== '—' && (
          <div className='sb-table__secondary'>{formatAttributes(variant.attributes)}</div>
        )}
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
