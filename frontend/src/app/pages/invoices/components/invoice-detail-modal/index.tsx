import {
  Alert,
  Button,
  DataTable,
  DateText,
  DescriptionList,
  Dialog,
  Money,
  StateView,
  StatusBadge,
  Tag,
  TransactionSummary,
  type DataColumn
} from '@/shared/design-system'
import type { InvoiceDetail, InvoiceItemDetail } from '@/shared/types/invoice.type'
import { formatNumber } from '@/shared/utils/number.util'
import { getInvoicePaymentMeta, INVOICE_TYPE_LABELS } from '../../invoice.util'

interface InvoiceDetailModalProps {
  invoice: InvoiceDetail | null
  loadingInvoiceId: number | null
  onClose: () => void
  onConfirm: (id: number) => void
  onCancel: (id: number) => void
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

const InvoiceDetailModal = ({ invoice, loadingInvoiceId, onClose, onConfirm, onCancel }: InvoiceDetailModalProps) => {
  const canResolveTransfer = invoice?.status === 'DRAFT' && invoice.paymentMethod === 'TRANSFER'
  const totalQuantity = invoice?.items.reduce((sum, item) => sum + Number(item.quantity), 0) ?? 0
  const paymentMeta = getInvoicePaymentMeta(invoice?.paymentMethod)
  const isBusy = invoice !== null && loadingInvoiceId === invoice.id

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
              rowKey='variantId'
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
                      Số tiền đã bao gồm chiết khấu và thuế GTGT tại thời điểm bán.
                    </span>
                  </div>
                  <div className='w-full max-w-xs shrink-0'>
                    <TransactionSummary
                      lines={[
                        { label: 'Tiền hàng', value: Number(invoice.subtotal) },
                        { label: 'Chiết khấu', value: -Number(invoice.discountAmount) },
                        { label: 'Thuế GTGT', value: Number(invoice.taxAmount) }
                      ]}
                      total={{ label: 'Tổng cộng', value: Number(invoice.totalAmount) }}
                    />
                  </div>
                </div>
              }
            />
          </div>
        </div>
      )}
    </Dialog>
  )
}

export default InvoiceDetailModal
