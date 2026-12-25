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
  type DataColumn
} from '@/shared/design-system'
import supplierService from '@/shared/services/supplier.service'
import type { SupplierPaymentAllocation, SupplierPaymentDetail } from '@/shared/types/supplier.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import PurchaseOrderDetailModal from '../../../purchase-orders/components/purchase-order-detail-modal'
import { SUPPLIER_PAYMENT_KIND_META, SUPPLIER_PAYMENT_METHOD_META } from '../../supplier.util'

interface SupplierPaymentDetailModalProps {
  open: boolean
  paymentId: number | null
  paymentCode?: string
  onCancel: () => void
}

const SupplierPaymentDetailModal = ({ open, paymentId, paymentCode, onCancel }: SupplierPaymentDetailModalProps) => {
  const [detail, setDetail] = useState<SupplierPaymentDetail | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)
  const [detailOrder, setDetailOrder] = useState<SupplierPaymentAllocation | null>(null)

  useEffect(() => {
    if (!open || !paymentId) {
      setDetail(null)
      setLoadError(null)
      setDetailOrder(null)
      return
    }
    let isCancelled = false

    const fetchDetail = async () => {
      setIsLoading(true)
      setLoadError(null)
      try {
        const response = await supplierService.getPaymentDetail(paymentId)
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
  }, [open, paymentId, reloadKey])

  const columns: DataColumn<SupplierPaymentAllocation>[] = [
    {
      key: 'purchaseOrderCode',
      title: 'Mã phiếu nhập',
      width: 190,
      render: (allocation) => (
        <span className='sb-mono text-text-strong font-medium'>{allocation.purchaseOrderCode}</span>
      )
    },
    {
      key: 'purchaseOrderDate',
      title: 'Ngày nhập',
      width: 120,
      render: (allocation) => <DateText value={allocation.purchaseOrderDate} />
    },
    {
      key: 'purchaseOrderTotalAmount',
      title: 'Tổng tiền phiếu nhập',
      width: 170,
      align: 'num',
      render: (allocation) => <Money value={Number(allocation.purchaseOrderTotalAmount)} />
    },
    {
      key: 'amount',
      title: 'Số tiền phân bổ',
      width: 160,
      align: 'num',
      render: (allocation) => <Money value={Number(allocation.amount)} tone='negative' strong />
    },
    {
      key: 'actions',
      title: 'Thao tác',
      width: 72,
      align: 'right',
      render: (allocation) => (
        <IconButton icon='eye' label='Xem chi tiết phiếu nhập' size='sm' onClick={() => setDetailOrder(allocation)} />
      )
    }
  ]

  const totalAllocated = detail?.allocations.reduce((sum, item) => sum + Number(item.amount), 0) ?? 0

  return (
    <Dialog
      open={open}
      size='lg'
      icon='dollar'
      title='Chi tiết phiếu chi'
      description={detail?.code ?? paymentCode ?? 'Thông tin phiếu chi nhà cung cấp'}
      onClose={onCancel}
      footer={
        <Button variant='secondary' onClick={onCancel}>
          Đóng
        </Button>
      }
    >
      <div className='flex flex-col gap-4'>
        {isLoading && !detail ? (
          <StateView compact kind='loading' />
        ) : loadError ? (
          <Alert
            tone='danger'
            title='Không tải được chi tiết phiếu chi'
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
                { label: 'Mã phiếu chi', value: <span className='sb-mono font-semibold'>{detail.code}</span> },
                { label: 'Ngày trả', value: <DateText value={detail.paymentDate} /> },
                { label: 'Nhà cung cấp', value: detail.supplierName },
                { label: 'Mã NCC', value: <span className='sb-mono'>{detail.supplierCode}</span> },
                { label: 'Số tiền', value: <Money value={Number(detail.amount)} tone='negative' strong /> },
                {
                  label: 'Hình thức',
                  value: (
                    <StatusBadge
                      kind='payment'
                      status={detail.paymentMethod}
                      label={SUPPLIER_PAYMENT_METHOD_META[detail.paymentMethod]}
                    />
                  )
                },
                {
                  label: 'Loại',
                  value: (
                    <Tag tone={SUPPLIER_PAYMENT_KIND_META[detail.kind].tone}>
                      {SUPPLIER_PAYMENT_KIND_META[detail.kind].label}
                    </Tag>
                  )
                },
                { label: 'Người lập', value: detail.createdBy },
                { label: 'Thời điểm lập', value: <DateText value={detail.createdAt} mode='datetime' /> },
                { label: 'Ghi chú', value: detail.note || <span className='text-text-muted'>—</span> }
              ]}
            />

            {detail.kind === 'OPENING' ? (
              <Alert tone='info' title='Phiếu chi trả nợ đầu kỳ'>
                Khoản trả này được trừ trực tiếp vào dư nợ đầu kỳ của nhà cung cấp, không phân bổ vào phiếu nhập nào.
              </Alert>
            ) : (
              <div className='flex flex-col gap-2'>
                <span className='text-text-strong font-semibold'>Phân bổ vào phiếu nhập</span>
                <div className='rounded-card border-border-subtle overflow-hidden border'>
                  <DataTable<SupplierPaymentAllocation>
                    compact
                    rowKey='purchaseOrderId'
                    columns={columns}
                    rows={detail.allocations}
                    stickyHeader={false}
                    empty={<StateView compact kind='empty' title='Phiếu chi chưa có phân bổ nào' />}
                    summary={
                      <div className='flex items-center justify-between gap-4'>
                        <span>Tổng đã phân bổ</span>
                        <Money value={totalAllocated} tone='negative' strong />
                      </div>
                    }
                  />
                </div>
              </div>
            )}
          </>
        ) : null}

        {/* Hộp chi tiết phiếu nhập mở chồng lên: Esc chỉ đóng lớp trên cùng */}
        <PurchaseOrderDetailModal
          open={Boolean(detailOrder)}
          orderId={detailOrder?.purchaseOrderId ?? null}
          orderCode={detailOrder?.purchaseOrderCode}
          onCancel={() => setDetailOrder(null)}
        />
      </div>
    </Dialog>
  )
}

export default SupplierPaymentDetailModal
