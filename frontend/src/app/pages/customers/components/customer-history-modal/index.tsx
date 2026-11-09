import { useEffect, useState } from 'react'
import {
  Alert,
  DataTable,
  DateText,
  DescriptionList,
  Dialog,
  IconButton,
  Money,
  Pagination,
  StateView,
  StatusBadge,
  Tag,
  type DataColumn
} from '@/shared/design-system'
import customerService from '@/shared/services/customer.service'
import type { Customer, CustomerInvoiceHistory, CustomerInvoiceSummary } from '@/shared/types/customer.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { INVOICE_PAYMENT_META, INVOICE_STATUS_META, INVOICE_TYPE_META } from '../../customer.util'
import CustomerInvoiceDetailModal from '../customer-invoice-detail-modal'

interface CustomerHistoryModalProps {
  open: boolean
  customer: Customer | null
  onCancel: () => void
}

const CustomerHistoryModal = ({ open, customer, onCancel }: CustomerHistoryModalProps) => {
  const [history, setHistory] = useState<CustomerInvoiceHistory | null>(null)
  const [page, setPage] = useState(0)
  const [pageSize, setPageSize] = useState(10)
  const [isLoading, setIsLoading] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [detailInvoiceId, setDetailInvoiceId] = useState<number | null>(null)

  // Mỗi khách mở lịch sử thì bắt đầu từ trang đầu
  useEffect(() => {
    if (open) {
      setPage(0)
      setPageSize(10)
      setHistory(null)
      setLoadError(null)
      setDetailInvoiceId(null)
    }
  }, [open, customer?.id])

  useEffect(() => {
    if (!open || !customer) return
    let isCancelled = false

    const fetchHistory = async () => {
      setIsLoading(true)
      setLoadError(null)
      try {
        const response = await customerService.getInvoices(customer.id, page, pageSize)
        if (!isCancelled) setHistory(response.data.data)
      } catch (error) {
        if (!isCancelled) setLoadError(getErrorMessage(error))
      } finally {
        if (!isCancelled) setIsLoading(false)
      }
    }

    void fetchHistory()
    return () => {
      isCancelled = true
    }
  }, [open, customer, page, pageSize])

  const columns: DataColumn<CustomerInvoiceSummary>[] = [
    {
      key: 'code',
      title: 'Mã hóa đơn',
      width: 160,
      render: (invoice) => <span className='sb-mono text-text-strong font-medium'>{invoice.code}</span>
    },
    {
      key: 'createdAt',
      title: 'Thời gian',
      width: 150,
      render: (invoice) => <DateText value={invoice.createdAt} mode='datetime' />
    },
    {
      key: 'type',
      title: 'Loại',
      width: 110,
      render: (invoice) => {
        const meta = INVOICE_TYPE_META[invoice.type]
        return <Tag tone={meta.tone}>{meta.label}</Tag>
      }
    },
    {
      key: 'paymentMethod',
      title: 'Thanh toán',
      width: 130,
      render: (invoice) =>
        invoice.paymentMethod ? (
          <StatusBadge
            kind='payment'
            status={invoice.paymentMethod}
            label={INVOICE_PAYMENT_META[invoice.paymentMethod]}
          />
        ) : (
          <span className='text-text-muted'>—</span>
        )
    },
    { key: 'itemCount', title: 'Số món', width: 90, align: 'num' },
    {
      key: 'totalAmount',
      title: 'Tổng tiền',
      width: 140,
      align: 'num',
      render: (invoice) => <Money value={Number(invoice.totalAmount)} strong />
    },
    {
      key: 'status',
      title: 'Trạng thái',
      width: 120,
      render: (invoice) => (
        <StatusBadge kind='invoice' status={invoice.status} label={INVOICE_STATUS_META[invoice.status].label} />
      )
    },
    {
      key: 'actions',
      title: 'Thao tác',
      width: 72,
      align: 'right',
      render: (invoice) => (
        <IconButton
          icon='eye'
          label='Xem chi tiết hóa đơn'
          size='sm'
          onClick={() => setDetailInvoiceId(invoice.invoiceId)}
        />
      )
    }
  ]

  return (
    <Dialog
      open={open}
      size='xl'
      icon='history'
      title='Lịch sử hóa đơn'
      description='Các hóa đơn của khách hàng'
      onClose={onCancel}
    >
      <div className='flex flex-col gap-4'>
        {customer && (
          <DescriptionList
            layout='stacked'
            items={[
              { label: 'Khách hàng', value: customer.name },
              { label: 'Mã khách', value: <span className='sb-mono'>{customer.code}</span> },
              { label: 'Điện thoại', value: customer.phone ? <span className='sb-num'>{customer.phone}</span> : '—' },
              { label: 'Email', value: customer.email || '—' }
            ]}
          />
        )}

        {loadError ? (
          <Alert tone='danger' title='Không tải được lịch sử hóa đơn'>
            {loadError}
          </Alert>
        ) : (
          <div className='rounded-card border-border-subtle overflow-hidden border'>
            <DataTable<CustomerInvoiceSummary>
              layout='fit'
              rowKey='invoiceId'
              columns={columns}
              rows={history?.invoices ?? []}
              loading={isLoading}
              empty={<StateView compact kind='empty' title='Khách hàng chưa có hóa đơn nào' />}
            />
            <div className='border-border-subtle border-t px-[18px] py-3'>
              <Pagination
                page={page + 1}
                pageSize={pageSize}
                total={history?.totalElements ?? 0}
                unit='hóa đơn'
                onChange={(nextPage) => setPage(nextPage - 1)}
                // Đổi số dòng thì quay về trang đầu, như Table cũ
                onPageSizeChange={(nextSize) => {
                  setPage(0)
                  setPageSize(nextSize)
                }}
              />
            </div>
          </div>
        )}

        {/* Hộp chi tiết mở chồng lên: Esc chỉ đóng lớp trên cùng là hộp chi tiết */}
        <CustomerInvoiceDetailModal
          open={Boolean(detailInvoiceId)}
          invoiceId={detailInvoiceId}
          onCancel={() => setDetailInvoiceId(null)}
        />
      </div>
    </Dialog>
  )
}

export default CustomerHistoryModal
