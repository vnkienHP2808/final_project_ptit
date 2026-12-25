import { useEffect, useState } from 'react'
import {
  Alert,
  Badge,
  Button,
  DataTable,
  DateText,
  DescriptionList,
  Dialog,
  Money,
  StateView,
  TransactionSummary,
  type DataColumn
} from '@/shared/design-system'
import purchaseOrderService from '@/shared/services/purchase-order.service'
import type { PurchaseOrderDetail, PurchaseOrderItem } from '@/shared/types/purchase-order.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import {
  formatPurchaseQuantity,
  formatPurchaseRate,
  PURCHASE_ORDER_STATUS_META,
  toPurchaseOrderDate
} from '../../purchase-order.util'

interface PurchaseOrderDetailModalProps {
  open: boolean
  orderId: number | null
  orderCode?: string
  onCancel: () => void
}

const itemColumns: DataColumn<PurchaseOrderItem>[] = [
  {
    key: 'sku',
    title: 'SKU',
    render: (item) => <span className='sb-mono text-text-strong font-semibold'>{item.sku}</span>
  },
  {
    key: 'name',
    title: 'Tên biến thể',
    render: (item) => <span className='sb-mono text-text-strong font-semibold'>{item.variantName}</span>
  },
  {
    key: 'unit',
    title: 'Đơn vị',
    width: 90,
    align: 'center',
    render: (item) => <span className='text-text-secondary'>{item.unit || '—'}</span>
  },
  {
    key: 'quantity',
    title: 'Số lượng',
    width: 110,
    align: 'num',
    render: (item) => formatPurchaseQuantity(Number(item.quantity))
  },
  {
    key: 'unitCost',
    title: 'Đơn giá nhập',
    width: 150,
    align: 'num',
    render: (item) => <Money value={Number(item.unitCost)} />
  },
  {
    key: 'taxRate',
    title: 'VAT',
    width: 90,
    align: 'num',
    render: (item) => formatPurchaseRate(Number(item.taxRate))
  },
  {
    key: 'taxAmount',
    title: 'Tiền thuế',
    width: 140,
    align: 'num',
    render: (item) => <Money value={Number(item.taxAmount)} />
  },
  {
    key: 'lineTotal',
    title: 'Thành tiền',
    width: 150,
    align: 'num',
    render: (item) => <Money value={Number(item.lineTotal)} strong />
  }
]

const PurchaseOrderDetailModal = ({ open, orderId, orderCode, onCancel }: PurchaseOrderDetailModalProps) => {
  const [detail, setDetail] = useState<PurchaseOrderDetail | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    if (!open || !orderId) {
      setDetail(null)
      setLoadError(null)
      return
    }
    let isCancelled = false

    const fetchDetail = async () => {
      setIsLoading(true)
      setLoadError(null)
      try {
        const response = await purchaseOrderService.getDetail(orderId)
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
  }, [open, orderId, reloadKey])

  const totalQuantity = detail?.items.reduce((sum, item) => sum + Number(item.quantity), 0) ?? 0
  const code = detail?.code ?? orderCode

  return (
    <Dialog
      open={open}
      onClose={onCancel}
      size='xl'
      icon='file-search'
      title='Chi tiết phiếu nhập'
      description={code ? <span className='sb-mono'>{code}</span> : 'Thông tin phiếu nhập hàng'}
      footer={<Button onClick={onCancel}>Đóng</Button>}
    >
      {isLoading && !detail ? (
        <StateView kind='loading' compact />
      ) : loadError ? (
        <Alert
          tone='danger'
          title='Không tải được chi tiết phiếu nhập'
          actions={
            <Button size='sm' onClick={() => setReloadKey((key) => key + 1)}>
              Thử lại
            </Button>
          }
        >
          {loadError}
        </Alert>
      ) : detail ? (
        <div className='flex flex-col gap-4'>
          <DescriptionList
            layout='stacked'
            items={[
              { label: 'Nhà cung cấp', value: detail.supplierName },
              { label: 'Kho nhập', value: detail.warehouseName },
              { label: 'Ngày nhập', value: <DateText value={toPurchaseOrderDate(detail.date)} /> },
              {
                label: 'Trạng thái',
                value: (
                  <Badge tone={PURCHASE_ORDER_STATUS_META[detail.status].tone}>
                    {PURCHASE_ORDER_STATUS_META[detail.status].label}
                  </Badge>
                )
              },
              {
                label: 'Số hóa đơn NCC',
                value: detail.supplierInvoiceNo ? <span className='sb-mono'>{detail.supplierInvoiceNo}</span> : '—'
              },
              { label: 'Ngày đến hạn', value: <DateText value={toPurchaseOrderDate(detail.dueDate)} /> },
              { label: 'Ghi chú', value: detail.note || '—' }
            ]}
          />

          <div className='rounded-card border-border-subtle overflow-hidden border'>
            <DataTable<PurchaseOrderItem>
              rowKey='variantId'
              columns={itemColumns}
              rows={detail.items}
              compact
              stickyHeader={false}
              empty={<StateView kind='empty' compact title='Phiếu nhập chưa có dòng hàng nào' />}
              summary={
                <div className='flex flex-wrap items-start justify-between gap-6'>
                  <div className='flex min-w-[220px] flex-1 flex-col gap-1'>
                    <span className='text-text-strong font-semibold'>Tổng kết phiếu nhập</span>
                    <span className='text-text-secondary'>
                      {detail.items.length} dòng hàng · {formatPurchaseQuantity(totalQuantity)} sản phẩm
                    </span>
                    <span className='text-text-muted text-xs'>
                      Tiền hàng và thuế GTGT được tính tự động theo từng dòng hàng.
                    </span>
                  </div>
                  <div className='w-full max-w-xs shrink-0'>
                    <TransactionSummary
                      lines={[
                        { label: 'Tiền hàng', value: Number(detail.subtotal) },
                        { label: 'Thuế GTGT', value: Number(detail.taxAmount) }
                      ]}
                      total={{ label: 'Tổng cộng', value: Number(detail.totalAmount) }}
                    />
                  </div>
                </div>
              }
            />
          </div>
        </div>
      ) : null}
    </Dialog>
  )
}

export default PurchaseOrderDetailModal
