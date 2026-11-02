import {
  Badge,
  Button,
  DataTable,
  DateText,
  IconButton,
  Money,
  Pagination,
  StateView,
  type DataColumn
} from '@/shared/design-system'
import type { PurchaseOrderListItem } from '@/shared/types/purchase-order.type'
import {
  PURCHASE_ORDER_PAYMENT_STATUS_META,
  PURCHASE_ORDER_STATUS_META,
  toPurchaseOrderDate
} from '../../purchase-order.util'

interface PurchaseOrderTableProps {
  data: PurchaseOrderListItem[]
  isLoading: boolean
  canWrite: boolean
  loadingActionId: number | null
  page: number
  pageSize: number
  total: number
  onPageChange: (page: number, size: number) => void
  onCreate: () => void
  onDetail: (order: PurchaseOrderListItem) => void
  onEdit: (order: PurchaseOrderListItem) => void
  onComplete: (order: PurchaseOrderListItem) => void
  onCancelOrder: (order: PurchaseOrderListItem) => void
}

const PurchaseOrderTable = ({
  data,
  isLoading,
  canWrite,
  loadingActionId,
  page,
  pageSize,
  total,
  onPageChange,
  onCreate,
  onDetail,
  onEdit,
  onComplete,
  onCancelOrder
}: PurchaseOrderTableProps) => {
  const columns: DataColumn<PurchaseOrderListItem>[] = [
    {
      key: 'code',
      title: 'Mã phiếu',
      // Cột gọn để cả bảng (kể cả Thao tác) vừa khung 1440 px có sidebar
      width: 118,
      render: (order) => <span className='sb-mono text-text-strong font-semibold'>{order.code}</span>
    },
    {
      key: 'supplier',
      title: 'Nhà cung cấp',
      render: (order) => (
        <div className='min-w-0'>
          <div className='text-text-strong truncate font-medium'>{order.nameSupplier}</div>
          <div className='text-text-muted text-xs'>{order.nameWarehouse}</div>
        </div>
      )
    },
    {
      key: 'supplierInvoiceNo',
      title: 'Số hóa đơn NCC',
      width: 112,
      render: (order) =>
        order.supplierInvoiceNo ? (
          <span className='sb-mono text-text-secondary'>{order.supplierInvoiceNo}</span>
        ) : (
          <span className='text-text-muted'>—</span>
        )
    },
    {
      key: 'date',
      title: 'Ngày nhập',
      width: 96,
      render: (order) => <DateText value={toPurchaseOrderDate(order.date)} className='text-text-secondary' />
    },
    {
      key: 'totalAmount',
      title: 'Tổng tiền',
      width: 116,
      align: 'num',
      render: (order) => <Money value={Number(order.totalAmount)} strong />
    },
    {
      key: 'paidAmount',
      title: 'Đã trả',
      width: 104,
      align: 'num',
      render: (order) => <Money value={Number(order.paidAmount)} />
    },
    {
      key: 'paymentStatus',
      title: 'Thanh toán',
      width: 124,
      render: (order) => {
        const meta = PURCHASE_ORDER_PAYMENT_STATUS_META[order.paymentStatus]
        return <Badge tone={meta.tone}>{meta.label}</Badge>
      }
    },
    {
      key: 'status',
      title: 'Trạng thái',
      width: 100,
      render: (order) => {
        const meta = PURCHASE_ORDER_STATUS_META[order.status]
        return <Badge tone={meta.tone}>{meta.label}</Badge>
      }
    },
    {
      key: 'actions',
      // Bảng nhiều cột phải cuộn ngang: giữ nút thao tác luôn nhìn thấy
      sticky: 'right',
      title: 'Thao tác',
      width: canWrite ? 132 : 72,
      align: 'right',
      render: (order) => {
        const isDraft = order.status === 'DRAFT'
        const isLoadingAction = loadingActionId === order.id

        return (
          <div className='flex justify-end gap-0.5'>
            <IconButton icon='eye' label='Xem chi tiết' size='sm' onClick={() => onDetail(order)} />
            {canWrite && isDraft && (
              <>
                <IconButton
                  icon='edit'
                  label='Sửa phiếu nháp'
                  size='sm'
                  loading={isLoadingAction}
                  onClick={() => onEdit(order)}
                />
                <IconButton
                  icon='check-circle'
                  label='Chốt phiếu nhập'
                  size='sm'
                  className='text-[color:var(--money-positive)]'
                  loading={isLoadingAction}
                  onClick={() => onComplete(order)}
                />
                <IconButton
                  icon='stop'
                  label='Hủy phiếu nháp'
                  size='sm'
                  variant='danger-ghost'
                  loading={isLoadingAction}
                  onClick={() => onCancelOrder(order)}
                />
              </>
            )}
          </div>
        )
      }
    }
  ]

  return (
    <>
      <DataTable<PurchaseOrderListItem>
        layout='fit'
        rowKey='id'
        columns={columns}
        rows={data}
        loading={isLoading}
        empty={
          <StateView
            kind='empty'
            compact
            title='Chưa có phiếu nhập nào phù hợp'
            actions={
              canWrite && (
                <Button variant='primary' icon='plus' onClick={onCreate}>
                  Lập phiếu nhập đầu tiên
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
          unit='phiếu'
          onChange={(nextPage) => onPageChange(nextPage, pageSize)}
          onPageSizeChange={(nextSize) => onPageChange(1, nextSize)}
        />
      </div>
    </>
  )
}

export default PurchaseOrderTable
