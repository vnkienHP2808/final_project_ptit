import { Button, DataTable, Pagination, StateView, Tag, Thumb, type DataColumn } from '@/shared/design-system'
import type { ProductSummary } from '@/shared/types/product.type'
import { formatStock, formatTaxRate, getStockTone } from '../../product.util'

interface ProductTableProps {
  data: ProductSummary[]
  isLoading: boolean
  canWrite: boolean
  /** Trang hiện tại của hook, đếm từ 0 */
  page: number
  pageSize: number
  total: number
  /** Chữ ký của hook: trang đếm từ 1 và số dòng mỗi trang */
  onPageChange: (page: number, size: number) => void
  onCreate: () => void
  /** Bấm dòng (hoặc Enter) mở trang chi tiết; sửa, xóa nằm ở trang chi tiết */
  onOpen: (product: ProductSummary) => void
}

const ProductTable = ({
  data,
  isLoading,
  canWrite,
  page,
  pageSize,
  total,
  onPageChange,
  onCreate,
  onOpen
}: ProductTableProps) => {
  const columns: DataColumn<ProductSummary>[] = [
    {
      key: 'name',
      title: 'Sản phẩm',
      width: 320,
      render: (product) => (
        <div className='flex min-w-0 items-center gap-3'>
          <Thumb size={40} src={product.imageUrl || undefined} alt={product.name} />
          <div className='min-w-0'>
            <div className='sb-table__primary line-clamp-1' title={product.name}>
              {product.name}
            </div>
            <div className='sb-table__secondary'>Đơn vị: {product.unit}</div>
          </div>
        </div>
      )
    },
    {
      key: 'categoryName',
      title: 'Nhóm',
      width: 160,
      render: (product) =>
        product.categoryName ? (
          <Tag>{product.categoryName}</Tag>
        ) : (
          <span className='text-text-muted'>Chưa phân nhóm</span>
        )
    },
    {
      key: 'tax',
      title: 'VAT',
      width: 140,
      render: (product) => (
        <div>
          <div className='sb-num text-text-strong font-medium'>{formatTaxRate(product.taxRate)}</div>
          <div className='sb-table__secondary truncate'>{product.taxName || '—'}</div>
        </div>
      )
    },
    {
      key: 'variant',
      title: 'Biến thể',
      width: 90,
      align: 'center',
      render: (product) => <span className='sb-num'>{product.totalVariant ?? 0}</span>
    },
    {
      key: 'stock',
      title: 'Tồn kho',
      width: 130,
      align: 'num',
      render: (product) => (
        <span className={`font-semibold ${getStockTone(product.totalQuantity)}`}>
          {formatStock(product.totalQuantity)}{' '}
          <span className='text-text-muted text-xs font-normal'>{product.unit}</span>
        </span>
      )
    },
    {
      key: 'actions',
      title: 'Thao tác',
      width: 160,
      align: 'right',
      render: (product) => (
        <Button size='sm' icon='eye' onClick={() => onOpen(product)}>
          Xem chi tiết
        </Button>
      )
    }
  ]

  return (
    <>
      <DataTable<ProductSummary>
        layout='fit'
        rowKey='productId'
        columns={columns}
        onRowClick={onOpen}
        chevron={false}
        rows={data}
        loading={isLoading}
        empty={
          <StateView
            compact
            kind='empty'
            title='Chưa có sản phẩm nào'
            actions={
              canWrite && (
                <Button size='sm' icon='plus' onClick={onCreate}>
                  Thêm sản phẩm đầu tiên
                </Button>
              )
            }
          />
        }
      />
      {total > 0 && (
        <div className='border-border-subtle border-t px-[18px] py-3'>
          {/* Hook giữ trang đếm từ 0, Pagination đếm từ 1; đổi số dòng thì quay về trang đầu */}
          <Pagination
            page={page + 1}
            pageSize={pageSize}
            total={total}
            unit='sản phẩm'
            onChange={(nextPage) => onPageChange(nextPage, pageSize)}
            onPageSizeChange={(nextSize) => onPageChange(1, nextSize)}
          />
        </div>
      )}
    </>
  )
}

export default ProductTable
