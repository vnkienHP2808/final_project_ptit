import { Button, DataTable, IconButton, Pagination, StateView, Tag, type DataColumn } from '@/shared/design-system'
import type { TaxCategory } from '@/shared/types/tax-category.type'
import { formatTaxDate, formatTaxRate, getTaxCategoryStatus, TAX_CATEGORY_STATUS_META } from '../../tax-category.util'

interface TaxCategoryTableProps {
  data: TaxCategory[]
  isLoading: boolean
  canWrite: boolean
  /** Trang hiện tại, đếm từ 0 như API */
  page: number
  pageSize: number
  total: number
  /** Trang đếm từ 1 (giống Ant Design trước đây) để giữ nguyên handler của use-tax-category-list */
  onPageChange: (page: number, size: number) => void
  onCreate: () => void
  onEdit: (category: TaxCategory) => void
  onAssign: (category: TaxCategory) => void
  onDelete: (category: TaxCategory) => void
}

// Phần bảng và phân trang; khung Card flush nằm ở trang cha
const TaxCategoryTable = ({
  data,
  isLoading,
  canWrite,
  page,
  pageSize,
  total,
  onPageChange,
  onCreate,
  onEdit,
  onAssign,
  onDelete
}: TaxCategoryTableProps) => {
  const columns: DataColumn<TaxCategory>[] = [
    {
      key: 'name',
      title: 'Tên mức thuế',
      render: (category) => (
        <div className='min-w-0'>
          <div className='sb-table__primary'>{category.name}</div>
          <div className='sb-table__secondary line-clamp-2 max-w-[320px]'>
            {category.description || 'Chưa có mô tả'}
          </div>
        </div>
      )
    },
    {
      key: 'rate',
      title: 'Thuế suất',
      width: 120,
      align: 'center',
      render: (category) => <Tag tone='info'>{formatTaxRate(category.rate)}%</Tag>
    },
    {
      key: 'effective',
      title: 'Khoảng hiệu lực',
      width: 220,
      render: (category) => {
        const to = formatTaxDate(category.effectiveTo)
        return (
          <div className='flex flex-col gap-0.5'>
            <span className='text-text-body text-sm'>
              Từ <span className='sb-num font-medium'>{formatTaxDate(category.effectiveFrom)}</span>
            </span>
            <span className='text-text-muted text-xs'>
              {to ? (
                <>
                  đến <span className='sb-num text-text-secondary font-medium'>{to}</span>
                </>
              ) : (
                'Không giới hạn'
              )}
            </span>
          </div>
        )
      }
    },
    {
      key: 'status',
      title: 'Trạng thái',
      width: 160,
      render: (category) => {
        const meta = TAX_CATEGORY_STATUS_META[getTaxCategoryStatus(category)]
        return <Tag tone={meta.tone}>{meta.label}</Tag>
      }
    }
  ]

  // Cột thao tác chỉ có khi được ghi, người chỉ đọc không thấy nút nào
  if (canWrite) {
    columns.push({
      key: 'actions',
      title: 'Thao tác',
      width: 130,
      align: 'right',
      render: (category) => {
        const isActive = getTaxCategoryStatus(category) === 'ACTIVE'
        return (
          <div className='flex justify-end gap-0.5'>
            <IconButton icon='edit' label='Sửa mức thuế' size='sm' onClick={() => onEdit(category)} />
            <IconButton
              icon='tags'
              label={isActive ? 'Gán mức thuế cho sản phẩm' : 'Chỉ gán được mức thuế đang hiệu lực trong hôm nay'}
              size='sm'
              disabled={!isActive}
              onClick={() => onAssign(category)}
            />
            <IconButton
              icon='delete'
              label='Xóa mức thuế'
              size='sm'
              variant='danger-ghost'
              onClick={() => onDelete(category)}
            />
          </div>
        )
      }
    })
  }

  return (
    <>
      <DataTable<TaxCategory>
        layout='fit'
        rowKey='id'
        columns={columns}
        rows={data}
        loading={isLoading}
        empty={
          <StateView
            compact
            kind='empty'
            title='Chưa có mức thuế nào được tạo'
            actions={
              canWrite && (
                <Button size='sm' icon='plus' onClick={onCreate}>
                  Thêm mức thuế đầu tiên
                </Button>
              )
            }
          />
        }
      />
      <div className='border-border-subtle border-t px-[18px] py-3'>
        <Pagination
          page={page + 1}
          pageSize={pageSize}
          total={total}
          unit='mức thuế'
          onChange={(nextPage) => onPageChange(nextPage, pageSize)}
          onPageSizeChange={(nextSize) => onPageChange(1, nextSize)}
        />
      </div>
    </>
  )
}

export default TaxCategoryTable
