import { useEffect, useState } from 'react'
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
import invoiceService from '@/shared/services/invoice.service'
import type { InvoiceDetail, InvoiceItemDetail } from '@/shared/types/invoice.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { formatNumber } from '@/shared/utils/number.util'
import { formatDiscountRate, INVOICE_PAYMENT_META, INVOICE_STATUS_META, INVOICE_TYPE_META } from '../../customer.util'

interface CustomerInvoiceDetailModalProps {
  open: boolean
  invoiceId: number | null
  onCancel: () => void
}

const CustomerInvoiceDetailModal = ({ open, invoiceId, onCancel }: CustomerInvoiceDetailModalProps) => {
  const [detail, setDetail] = useState<InvoiceDetail | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    if (!open || !invoiceId) {
      setDetail(null)
      setLoadError(null)
      return
    }
    let isCancelled = false

    const fetchDetail = async () => {
      setIsLoading(true)
      setLoadError(null)
      try {
        const response = await invoiceService.getDetail(invoiceId)
        if (!isCancelled) setDetail(response.data.data)
      } catch (error) {
        if (!isCancelled) setLoadError(getErrorMessage(error))
      } finally {
        if (!isCancelled) setIsLoading(false)
      }
    }

    void fetchDetail()
    return () => {
      isCancelled = true
    }
  }, [open, invoiceId, reloadKey])

  const columns: DataColumn<InvoiceItemDetail>[] = [
    {
      key: 'sku',
      title: 'SKU',
      width: 150,
      render: (item) => <span className='sb-mono text-text-strong font-medium'>{item.sku}</span>
    },
    { key: 'variantName', title: 'Sản phẩm', width: 200 },
    {
      key: 'quantity',
      title: 'SL',
      width: 90,
      align: 'num',
      render: (item) => formatNumber(Number(item.quantity))
    },
    {
      key: 'unitPrice',
      title: 'Đơn giá',
      width: 130,
      align: 'num',
      render: (item) => <Money value={Number(item.unitPrice)} />
    },
    {
      key: 'discountRate',
      title: 'Chiết khấu',
      width: 100,
      align: 'num',
      render: (item) => formatDiscountRate(Number(item.discountRate))
    },
    {
      key: 'discountAmount',
      title: 'Tiền CK',
      width: 120,
      align: 'num',
      render: (item) => <Money value={Number(item.discountAmount)} />
    },
    {
      key: 'taxRate',
      title: 'VAT',
      width: 80,
      align: 'num',
      render: (item) => formatDiscountRate(Number(item.taxRate))
    },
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

  const totalQuantity = detail?.items.reduce((sum, item) => sum + Number(item.quantity), 0) ?? 0

  return (
    <Dialog
      open={open}
      size='xl'
      icon='file-text'
      title='Chi tiết hóa đơn'
      description={detail ? <span className='sb-mono'>{detail.code}</span> : 'Thông tin hóa đơn bán hàng'}
      onClose={onCancel}
      footer={<Button onClick={onCancel}>Đóng</Button>}
    >
      <div className='flex flex-col gap-4'>
        {isLoading && !detail ? (
          <StateView kind='loading' />
        ) : loadError ? (
          <Alert
            tone='danger'
            title='Không tải được chi tiết hóa đơn'
            actions={
              <Button size='sm' icon='reload' onClick={() => setReloadKey((key) => key + 1)}>
                Thử lại
              </Button>
            }
          >
            {loadError}
          </Alert>
        ) : detail ? (
          <>
            <DescriptionList
              layout='stacked'
              items={[
                {
                  label: 'Mã hóa đơn',
                  value: <span className='sb-mono text-text-strong font-semibold'>{detail.code}</span>
                },
                {
                  label: 'Loại',
                  value: <Tag tone={INVOICE_TYPE_META[detail.type].tone}>{INVOICE_TYPE_META[detail.type].label}</Tag>
                },
                ...(detail.originalInvoiceCode
                  ? [
                      {
                        label: 'Hóa đơn gốc',
                        value: (
                          <span className='sb-mono text-text-strong font-semibold'>{detail.originalInvoiceCode}</span>
                        )
                      }
                    ]
                  : []),
                ...(detail.type === 'RETURN' ? [{ label: 'Lý do trả hàng', value: detail.returnReason || '—' }] : []),
                { label: 'Khách hàng', value: detail.customerName || 'Khách lẻ' },
                {
                  label: 'Điện thoại',
                  value: detail.customerPhone ? <span className='sb-num'>{detail.customerPhone}</span> : '—'
                },
                { label: 'Kho bán', value: detail.warehouseName },
                {
                  label: 'Thanh toán',
                  value: detail.paymentMethod ? (
                    <StatusBadge
                      kind='payment'
                      status={detail.paymentMethod}
                      label={INVOICE_PAYMENT_META[detail.paymentMethod]}
                    />
                  ) : (
                    '—'
                  )
                },
                {
                  label: 'Trạng thái',
                  value: (
                    <StatusBadge
                      kind='invoice'
                      status={detail.status}
                      label={INVOICE_STATUS_META[detail.status].label}
                    />
                  )
                },
                { label: 'Thời gian', value: <DateText value={detail.createdAt} mode='datetime' /> },
                { label: 'Người tạo', value: detail.createdByName || '—' },
                { label: 'Số món', value: detail.items.length }
              ]}
            />

            <div className='rounded-card border-border-subtle overflow-hidden border'>
              <DataTable<InvoiceItemDetail>
                compact
                rowKey='id'
                columns={columns}
                rows={detail.items}
                empty={<StateView compact kind='empty' title='Hóa đơn chưa có dòng hàng nào' />}
                // Hàng tổng cuối bảng: số dòng, số lượng và các khoản tiền; dòng "Tổng cộng" bằng tổng tiền hóa đơn
                summary={
                  <div className='flex flex-wrap items-start justify-between gap-6'>
                    <div className='flex min-w-[220px] flex-1 flex-col gap-1'>
                      <span>Tổng kết hóa đơn</span>
                      <span className='text-text-secondary text-sm font-normal'>
                        {detail.items.length} dòng hàng · {formatNumber(totalQuantity)} sản phẩm
                      </span>
                      <span className='text-text-muted text-xs font-normal'>
                        {detail.type === 'RETURN'
                          ? 'Số tiền hoàn theo giá, chiết khấu và thuế của hóa đơn gốc.'
                          : 'Số tiền đã bao gồm chiết khấu và thuế GTGT tại thời điểm bán.'}
                      </span>
                    </div>
                    <div className='w-full max-w-xs shrink-0 font-normal'>
                      <TransactionSummary
                        lines={[
                          { label: 'Tiền hàng', value: Number(detail.subtotal) },
                          { label: 'Chiết khấu', value: -Number(detail.discountAmount), tone: 'negative' },
                          { label: 'Thuế GTGT', value: Number(detail.taxAmount) }
                        ]}
                        total={{
                          label: detail.type === 'RETURN' ? 'Tổng hoàn khách' : 'Tổng cộng',
                          value: Number(detail.totalAmount)
                        }}
                      />
                    </div>
                  </div>
                }
              />
            </div>
          </>
        ) : null}
      </div>
    </Dialog>
  )
}

export default CustomerInvoiceDetailModal
