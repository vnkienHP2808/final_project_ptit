import {
  Button,
  DataTable,
  IconButton,
  Pagination,
  StateView,
  StatusBadge,
  type DataColumn
} from '@/shared/design-system'
import type { StocktakeSummary } from '@/shared/types/stocktake.type'
import { formatStocktakeDate, isEditableStatus } from '../../stocktake.util'

interface StocktakeTableProps {
  data: StocktakeSummary[]
  isLoading: boolean
  /** Trang hiện tại, đếm từ 0 như API */
  page: number
  pageSize: number
  total: number
  /** Trang đếm từ 1 (giống Ant Design trước đây) để giữ nguyên handler của use-stocktake-list */
  onPageChange: (page: number, size: number) => void
  onCreate: () => void
  onDetail: (stocktake: StocktakeSummary) => void
  onSubmit: (id: number) => void
  onApprove: (id: number) => void
  onReject: (stocktake: StocktakeSummary) => void
  onDelete: (stocktake: StocktakeSummary) => void
}

// Phần bảng và phân trang; khung Card flush cùng thanh lọc nằm ở trang cha
const StocktakeTable = ({
  data,
  isLoading,
  page,
  pageSize,
  total,
  onPageChange,
  onCreate,
  onDetail,
  onSubmit,
  onApprove,
  onReject,
  onDelete
}: StocktakeTableProps) => {
  const columns: DataColumn<StocktakeSummary>[] = [
    {
      key: 'code',
      title: 'Mã phiếu',
      width: 180,
      render: (stocktake) => <span className='sb-mono text-text-strong font-semibold'>{stocktake.code}</span>
    },
    {
      key: 'status',
      title: 'Trạng thái',
      width: 140,
      render: (stocktake) => <StatusBadge kind='stocktake' status={stocktake.status} size='sm' />
    },
    {
      key: 'warehouseName',
      title: 'Kho',
      width: 170,
      render: (stocktake) => <span className='text-text-secondary'>{stocktake.warehouseName}</span>
    },
    {
      key: 'stocktakeDate',
      title: 'Ngày kiểm kê',
      width: 130,
      render: (stocktake) => (
        <span className='sb-num text-text-secondary'>{formatStocktakeDate(stocktake.stocktakeDate)}</span>
      )
    },
    {
      key: 'note',
      title: 'Ghi chú',
      width: 240,
      render: (stocktake) => (
        <div className='max-w-[320px]'>
          <div className='text-text-secondary line-clamp-2'>{stocktake.note || 'Không có ghi chú'}</div>
          {stocktake.status === 'REJECTED' && stocktake.rejectReason && (
            <div className='text-status-danger-fg mt-1 line-clamp-2 text-xs'>Lý do: {stocktake.rejectReason}</div>
          )}
        </div>
      )
    },
    {
      key: 'createdByName',
      title: 'Người lập',
      width: 160,
      render: (stocktake) => (
        <div className='text-text-secondary'>
          <div>{stocktake.createdByName || '—'}</div>
          {stocktake.approvedByName && <div className='text-text-muted text-xs'>Duyệt: {stocktake.approvedByName}</div>}
        </div>
      )
    },
    {
      key: 'actions',
      title: 'Thao tác',
      width: 150,
      align: 'right',
      render: (stocktake) => (
        <div className='flex justify-end gap-0.5'>
          <IconButton icon='eye' label='Xem chi tiết phiếu kiểm kê' size='sm' onClick={() => onDetail(stocktake)} />
          {isEditableStatus(stocktake.status) && (
            <IconButton icon='send' label='Gửi duyệt phiếu kiểm kê' size='sm' onClick={() => onSubmit(stocktake.id)} />
          )}
          {stocktake.status === 'DRAFT' && (
            <IconButton
              icon='delete'
              label='Xóa phiếu kiểm kê nháp'
              size='sm'
              variant='danger-ghost'
              onClick={() => onDelete(stocktake)}
            />
          )}
          {stocktake.status === 'PENDING_APPROVAL' && (
            <>
              <IconButton
                icon='check-circle'
                label='Duyệt phiếu kiểm kê'
                size='sm'
                onClick={() => onApprove(stocktake.id)}
              />
              <IconButton
                icon='close-circle'
                label='Từ chối phiếu kiểm kê'
                size='sm'
                variant='danger-ghost'
                onClick={() => onReject(stocktake)}
              />
            </>
          )}
        </div>
      )
    }
  ]

  return (
    <>
      <DataTable<StocktakeSummary>
        layout='fit'
        rowKey='id'
        columns={columns}
        rows={data}
        loading={isLoading}
        empty={
          <StateView
            compact
            kind='empty'
            title='Chưa có phiếu kiểm kê nào'
            actions={
              <Button size='sm' icon='plus' onClick={onCreate}>
                Tạo phiếu kiểm kê đầu tiên
              </Button>
            }
          />
        }
      />
      <div className='border-border-subtle border-t px-[18px] py-3'>
        <Pagination
          page={page + 1}
          pageSize={pageSize}
          total={total}
          unit='phiếu'
          onChange={(nextPage) => onPageChange(nextPage, pageSize)}
          onPageSizeChange={(nextSize) => onPageChange(1, nextSize)}
        />
      </div>
    </>
  )
}

export default StocktakeTable
