import { useEffect, useState } from 'react'
import {
  Alert,
  Button,
  DataTable,
  DateText,
  DescriptionList,
  Dialog,
  IconButton,
  Money,
  StateView,
  StatusBadge,
  Tag,
  TransactionSummary,
  type DataColumn
} from '@/shared/design-system'
import invoiceService from '@/shared/services/invoice.service'
import type { InvoiceDetail, InvoiceItemDetail, InvoiceSummary } from '@/shared/types/invoice.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { formatNumber } from '@/shared/utils/number.util'
import { getInvoicePaymentMeta, INVOICE_TYPE_LABELS } from '../../invoice.util'

interface InvoiceDetailModalProps {
  invoice: InvoiceDetail | null
  loadingInvoiceId: number | null
  onClose: () => void
  onConfirm: (id: number) => void
  onCancel: (id: number) => void
  /** Bỏ trống khi người dùng không có quyền bán hàng: ẩn nút "Trả hàng" */
  onReturn?: (invoice: { id: number; code: string }) => void
  onOpenInvoice: (invoice: InvoiceSummary) => void
}

const percent = (value: number) => `${Number(value).toLocaleString('vi-VN')}%`

const itemColumns: DataColumn<InvoiceItemDetail>[] = [
  {
    key: 'sku',
    title: 'SKU',
    width: 140,
    render: (item) => <span className='sb-mono text-text-strong font-semibold'>{item.sku}</span>
  },
  { key: 'variantName', title: 'Sản phẩm', width: 200 },
  { key: 'quantity', title: 'SL', width: 80, align: 'num', render: (item) => formatNumber(Number(item.quantity)) },
  {
    key: 'unitPrice',
    title: 'Đơn giá',
    width: 120,
    align: 'num',
    render: (item) => <Money value={Number(item.unitPrice)} />
  },
  { key: 'discountRate', title: 'Chiết khấu', width: 110, align: 'num', render: (item) => percent(item.discountRate) },
  {
    key: 'discountAmount',
    title: 'Tiền CK',
    width: 120,
    align: 'num',
    render: (item) => <Money value={Number(item.discountAmount)} />
  },
  { key: 'taxRate', title: 'VAT', width: 80, align: 'num', render: (item) => percent(item.taxRate) },
  {
    key: 'taxAmount',
    title: 'Tiền thuế',
    width: 120,
    align: 'num',
    render: (item) => <Money value={Number(item.taxAmount)} />
  },
  {
    key: 'lineTotal',
    title: 'Thành tiền',
    width: 140,
    align: 'num',
    render: (item) => <Money value={Number(item.lineTotal)} strong />
  }
]

const InvoiceDetailModal = ({
  invoice,
  loadingInvoiceId,
  onClose,
  onConfirm,
  onCancel,
  onReturn,
  onOpenInvoice
}: InvoiceDetailModalProps) => {
  const [returnHistory, setReturnHistory] = useState<InvoiceSummary[]>([])
  const [isLoadingReturns, setIsLoadingReturns] = useState(false)
  const [returnsError, setReturnsError] = useState<string | null>(null)

  const canResolveTransfer = invoice?.status === 'DRAFT' && invoice.paymentMethod === 'TRANSFER'
  const canShowReturnHistory = invoice?.type === 'SALE' && invoice.status === 'COMPLETED'
  const totalQuantity = invoice?.items.reduce((sum, item) => sum + Number(item.quantity), 0) ?? 0
  const paymentMeta = getInvoicePaymentMeta(invoice?.paymentMethod)
  const isBusy = invoice !== null && loadingInvoiceId === invoice.id

  const invoiceId = invoice?.id

  // Chỉ hóa đơn bán đã hoàn tất mới có phiếu trả; các loại khác không gọi API
  useEffect(() => {
    if (!canShowReturnHistory || !invoiceId) {
      setReturnHistory([])
      setIsLoadingReturns(false)
      setReturnsError(null)
      return
    }

    let isCancelled = false
    setIsLoadingReturns(true)
    setReturnsError(null)

    const fetchReturns = async () => {
      try {
        const response = await invoiceService.getReturns(invoiceId)
        if (!isCancelled) setReturnHistory(response.data.data)
      } catch (error) {
        if (!isCancelled) setReturnsError(getErrorMessage(error))
      } finally {
        if (!isCancelled) setIsLoadingReturns(false)
      }
    }

    void fetchReturns()
    return () => {
      isCancelled = true
    }
  }, [canShowReturnHistory, invoiceId])

  const returnColumns: DataColumn<InvoiceSummary>[] = [
    {
      key: 'code',
      title: 'Mã phiếu trả',
      width: 160,
      render: (row) => <span className='sb-mono text-text-strong font-semibold'>{row.code}</span>
    },
    {
      key: 'createdAt',
      title: 'Thời gian',
      width: 150,
      render: (row) => <DateText value={row.createdAt} mode='datetime' className='text-text-secondary' />
    },
    {
      key: 'totalAmount',
      title: 'Đã hoàn',
      width: 140,
      align: 'num',
      render: (row) => <Money value={Number(row.totalAmount)} strong />
    },
    {
      key: 'status',
      title: 'Trạng thái',
      width: 130,
      render: (row) => <StatusBadge kind='invoice' status={row.status} />
    },
    {
      key: 'actions',
      title: '',
      width: 52,
      align: 'right',
      render: (row) => (
        <IconButton icon='eye' label={`Xem phiếu trả ${row.code}`} size='sm' onClick={() => onOpenInvoice(row)} />
      )
    }
  ]

  return (
    <Dialog
      open={Boolean(invoice)}
      onClose={onClose}
      size='xl'
      icon='file-text'
      title='Chi tiết hóa đơn'
      description={invoice ? <span className='sb-mono'>{invoice.code}</span> : 'Thông tin hóa đơn bán hàng'}
      footer={
        <>
          <Button onClick={onClose}>Đóng</Button>
          {invoice && canResolveTransfer && (
            <>
              <Button variant='danger' icon='close-circle' loading={isBusy} onClick={() => onCancel(invoice.id)}>
                Hủy hóa đơn
              </Button>
              <Button variant='primary' icon='check-circle' loading={isBusy} onClick={() => onConfirm(invoice.id)}>
                Xác nhận đã nhận tiền
              </Button>
            </>
          )}
          {invoice && canShowReturnHistory && onReturn && (
            <Button
              variant='primary'
              icon='undo'
              loading={isBusy}
              onClick={() => onReturn({ id: invoice.id, code: invoice.code })}
            >
              Trả hàng
            </Button>
          )}
        </>
      }
    >
      {invoice && (
        <div className='flex flex-col gap-4'>
          <DescriptionList
            layout='stacked'
            items={[
              { label: 'Mã hóa đơn', value: <span className='sb-mono font-semibold'>{invoice.code}</span> },
              {
                label: 'Loại',
                value: (
                  <Tag tone={invoice.type === 'RETURN' ? 'attention' : 'info'}>{INVOICE_TYPE_LABELS[invoice.type]}</Tag>
                )
              },
              ...(invoice.originalInvoiceCode
                ? [
                    {
                      label: 'Hóa đơn gốc',
                      value: (
                        <span className='sb-mono text-text-strong font-semibold'>{invoice.originalInvoiceCode}</span>
                      )
                    }
                  ]
                : []),
              ...(invoice.type === 'RETURN' ? [{ label: 'Lý do trả hàng', value: invoice.returnReason || '—' }] : []),
              { label: 'Khách hàng', value: invoice.customerName || 'Khách lẻ' },
              { label: 'Điện thoại', value: invoice.customerPhone || '—' },
              { label: 'Kho bán', value: invoice.warehouseName },
              {
                label: 'Thanh toán',
                value: <StatusBadge kind='payment' status={invoice.paymentMethod ?? 'NONE'} label={paymentMeta.label} />
              },
              { label: 'Trạng thái', value: <StatusBadge kind='invoice' status={invoice.status} /> },
              { label: 'Thời gian', value: <DateText value={invoice.createdAt} mode='datetime' /> },
              { label: 'Người tạo', value: invoice.createdByName || '—' },
              {
                label: 'Điểm tích lũy',
                value: invoice.earnedPoints > 0 ? `+${formatNumber(invoice.earnedPoints)} điểm` : '—'
              },
              { label: 'Số dòng hàng', value: invoice.items.length }
            ]}
          />

          {invoice.stockWarnings.length > 0 && (
            <Alert tone='warning' title='Cảnh báo tồn kho âm sau khi bán'>
              {invoice.stockWarnings
                .map(
                  (warning) =>
                    `${warning.sku} | ${warning.variantName}:  còn ${formatNumber(Number(warning.availableStock))}`
                )
                .join('; ')}
            </Alert>
          )}

          <div className='rounded-card border-border-subtle overflow-hidden border'>
            <DataTable<InvoiceItemDetail>
              rowKey='id'
              columns={itemColumns}
              rows={invoice.items}
              compact
              stickyHeader={false}
              empty={<StateView kind='empty' compact title='Hóa đơn chưa có dòng hàng nào' />}
              summary={
                <div className='flex flex-wrap items-start justify-between gap-6'>
                  <div className='flex min-w-[220px] flex-1 flex-col gap-1'>
                    <span className='text-text-strong font-semibold'>Tổng kết hóa đơn</span>
                    <span className='text-text-secondary'>
                      {invoice.items.length} dòng hàng · {formatNumber(totalQuantity)} sản phẩm
                    </span>
                    <span className='text-text-muted text-xs'>
                      {invoice.type === 'RETURN'
                        ? 'Số tiền hoàn theo giá, chiết khấu và thuế của hóa đơn gốc.'
                        : 'Số tiền đã bao gồm chiết khấu và thuế GTGT tại thời điểm bán.'}
                    </span>
                  </div>
                  <div className='w-full max-w-xs shrink-0'>
                    <TransactionSummary
                      lines={[
                        { label: 'Tiền hàng', value: Number(invoice.subtotal) },
                        { label: 'Chiết khấu', value: -Number(invoice.discountAmount) },
                        { label: 'Thuế GTGT', value: Number(invoice.taxAmount) }
                      ]}
                      total={{
                        label: invoice.type === 'RETURN' ? 'Tổng hoàn khách' : 'Tổng cộng',
                        value: Number(invoice.totalAmount)
                      }}
                    />
                  </div>
                </div>
              }
            />
          </div>

          {canShowReturnHistory && (
            <div className='flex flex-col gap-2'>
              <div className='flex items-center gap-2'>
                <span className='text-text-strong font-semibold'>Lịch sử trả hàng</span>
                {returnHistory.length > 0 && <Tag tone='attention'>{returnHistory.length} phiếu</Tag>}
              </div>
              {returnsError ? (
                <Alert tone='warning' title='Không tải được lịch sử trả hàng'>
                  {returnsError}
                </Alert>
              ) : (
                <div className='rounded-card border-border-subtle overflow-hidden border'>
                  <DataTable<InvoiceSummary>
                    rowKey='id'
                    columns={returnColumns}
                    rows={returnHistory}
                    loading={isLoadingReturns}
                    compact
                    stickyHeader={false}
                    empty={<StateView kind='empty' compact title='Chưa có phiếu trả hàng nào' />}
                  />
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </Dialog>
  )
}

export default InvoiceDetailModal
