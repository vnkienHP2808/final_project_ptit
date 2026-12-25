import {
  Button,
  DataTable,
  DateText,
  IconButton,
  Money,
  Pagination,
  StateView,
  StatusBadge,
  Tag,
  type DataColumn
} from '@/shared/design-system'
import type { InvoiceSummary } from '@/shared/types/invoice.type'
import { getInvoicePaymentMeta, INVOICE_TYPE_LABELS } from '../../invoice.util'

interface InvoiceTableProps {
  data: InvoiceSummary[]
  isLoading: boolean
  loadingInvoiceId: number | null
  page: number
  pageSize: number
  total: number
  onPageChange: (page: number, size: number) => void
  /** Bỏ trống khi người dùng không có quyền bán hàng: ẩn nút "Bán đơn đầu tiên" */
  onOpenPos?: () => void
  onDetail: (invoice: InvoiceSummary) => void
  /** Bỏ trống khi người dùng không có quyền bán hàng: ẩn nút "Trả hàng" */
  onReturn?: (invoice: InvoiceSummary) => void
  onConfirm: (id: number) => void
  onCancel: (id: number) => void
}

const InvoiceTable = ({
  data,
  isLoading,
  loadingInvoiceId,
  page,
  pageSize,
  total,
  onPageChange,
  onOpenPos,
  onDetail,
  onReturn,
  onConfirm,
  onCancel
}: InvoiceTableProps) => {
  const columns: DataColumn<InvoiceSummary>[] = [
    {
      key: 'code',
      title: 'Mã hóa đơn',
      width: 150,
      render: (invoice) => (
        <div className='flex flex-col items-start gap-1'>
          <span className='sb-mono text-text-strong font-semibold'>{invoice.code}</span>
          <Tag tone={invoice.type === 'RETURN' ? 'attention' : 'info'}>{INVOICE_TYPE_LABELS[invoice.type]}</Tag>
        </div>
      )
    },
    {
      key: 'createdAt',
      title: 'Thời gian',
      width: 150,
      render: (invoice) => <DateText value={invoice.createdAt} mode='datetime' className='text-text-secondary' />
    },
    {
      key: 'customer',
      title: 'Khách hàng',
      width: 210,
      render: (invoice) => (
        <div className='min-w-0'>
          <div className='text-text-strong truncate font-medium'>{invoice.customerName || 'Khách lẻ'}</div>
          <div className='text-text-muted text-xs'>{invoice.customerPhone || 'Chưa có SĐT'}</div>
        </div>
      )
    },
    {
      key: 'warehouseName',
      title: 'Kho',
      width: 130,
      render: (invoice) => <span className='text-text-secondary'>{invoice.warehouseName}</span>
    },
    {
      key: 'paymentMethod',
      title: 'Thanh toán',
      width: 150,
      render: (invoice) => (
        <StatusBadge
          kind='payment'
          status={invoice.paymentMethod ?? 'NONE'}
          label={getInvoicePaymentMeta(invoice.paymentMethod).label}
        />
      )
    },
    {
      key: 'totalAmount',
      title: 'Tổng tiền',
      width: 150,
      align: 'num',
      render: (invoice) => (
        <div>
          <Money value={Number(invoice.totalAmount)} strong />
          <div className='text-text-muted text-xs'>
            <Money value={Number(invoice.taxAmount)} /> VAT
          </div>
        </div>
      )
    },
    {
      key: 'status',
      title: 'Trạng thái',
      width: 140,
      render: (invoice) => <StatusBadge kind='invoice' status={invoice.status} />
    },
    {
      key: 'actions',
      title: 'Thao tác',
      width: 140,
      align: 'right',
      render: (invoice) => {
        const canResolveTransfer = invoice.status === 'DRAFT' && invoice.paymentMethod === 'TRANSFER'
        const canReturn = invoice.type === 'SALE' && invoice.status === 'COMPLETED' && Boolean(onReturn)
        const isBusy = loadingInvoiceId === invoice.id

        return (
          <div className='flex justify-end gap-0.5'>
            <IconButton
              icon='eye'
              label='Xem chi tiết hóa đơn'
              size='sm'
              loading={isBusy}
              onClick={() => onDetail(invoice)}
            />
            {canReturn && (
              <IconButton
                icon='undo'
                label='Trả hàng'
                size='sm'
                variant='secondary'
                loading={isBusy}
                onClick={() => onReturn?.(invoice)}
              />
            )}
            {canResolveTransfer && (
              <>
                <IconButton
                  icon='check-circle'
                  label='Xác nhận đã nhận tiền chuyển khoản'
                  size='sm'
                  loading={isBusy}
                  onClick={() => onConfirm(invoice.id)}
                />
                <IconButton
                  icon='close-circle'
                  label='Hủy hóa đơn chờ chuyển khoản'
                  size='sm'
                  variant='danger-ghost'
                  loading={isBusy}
                  onClick={() => onCancel(invoice.id)}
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
      <DataTable<InvoiceSummary>
        layout='fit'
        rowKey='id'
        columns={columns}
        rows={data}
        loading={isLoading}
        empty={
          <StateView
            kind='empty'
            compact
            title='Chưa có hóa đơn nào trong khoảng thời gian này'
            actions={
              onOpenPos && (
                <Button variant='primary' icon='shopping-cart' onClick={onOpenPos}>
                  Bán đơn đầu tiên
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
          unit='hóa đơn'
          onChange={(nextPage) => onPageChange(nextPage, pageSize)}
          onPageSizeChange={(nextSize) => onPageChange(1, nextSize)}
        />
      </div>
    </>
  )
}

export default InvoiceTable
