import { useEffect, useState } from 'react'
import {
  Alert,
  Badge,
  DataTable,
  DateText,
  Dialog,
  IconButton,
  Money,
  Pagination,
  StateView,
  StatusBadge,
  Tabs,
  Tag,
  type DataColumn
} from '@/shared/design-system'
import supplierService from '@/shared/services/supplier.service'
import type { SupplierPayment, SupplierPurchaseOrderSummary, SupplierRef } from '@/shared/types/supplier.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import PurchaseOrderDetailModal from '../../../purchase-orders/components/purchase-order-detail-modal'
import SupplierPaymentDetailModal from '../supplier-payment-detail-modal'
import {
  SUPPLIER_PAYMENT_KIND_META,
  SUPPLIER_PAYMENT_METHOD_META,
  SUPPLIER_PAYMENT_STATUS_META,
  SUPPLIER_PO_STATUS_META
} from '../../supplier.util'

interface SupplierHistoryModalProps {
  open: boolean
  supplier: SupplierRef | null
  onCancel: () => void
}

type HistoryTab = 'purchase-orders' | 'payments'

const SupplierHistoryModal = ({ open, supplier, onCancel }: SupplierHistoryModalProps) => {
  const [activeTab, setActiveTab] = useState<HistoryTab>('purchase-orders')

  const [purchaseOrders, setPurchaseOrders] = useState<SupplierPurchaseOrderSummary[]>([])
  const [poTotal, setPoTotal] = useState(0)
  const [poPage, setPoPage] = useState(0)
  const [poPageSize, setPoPageSize] = useState(10)
  const [isPoLoading, setIsPoLoading] = useState(false)
  const [poError, setPoError] = useState<string | null>(null)
  const [detailOrder, setDetailOrder] = useState<SupplierPurchaseOrderSummary | null>(null)

  const [payments, setPayments] = useState<SupplierPayment[]>([])
  const [paymentTotal, setPaymentTotal] = useState(0)
  const [paymentPage, setPaymentPage] = useState(0)
  const [paymentPageSize, setPaymentPageSize] = useState(10)
  const [isPaymentLoading, setIsPaymentLoading] = useState(false)
  const [paymentError, setPaymentError] = useState<string | null>(null)
  const [detailPayment, setDetailPayment] = useState<SupplierPayment | null>(null)

  useEffect(() => {
    if (!open) return
    setActiveTab('purchase-orders')
    setPoPage(0)
    setPoPageSize(10)
    setPaymentPage(0)
    setPaymentPageSize(10)
    setPurchaseOrders([])
    setPayments([])
    setPoError(null)
    setPaymentError(null)
    setDetailOrder(null)
    setDetailPayment(null)
  }, [open, supplier?.id])

  useEffect(() => {
    if (!open || !supplier) return
    let isCancelled = false

    const fetchPurchaseOrders = async () => {
      setIsPoLoading(true)
      setPoError(null)
      try {
        const response = await supplierService.getPurchaseOrders(supplier.id, poPage, poPageSize)
        if (isCancelled) return
        setPurchaseOrders(response.data.data.content)
        setPoTotal(response.data.data.totalElements)
      } catch (error) {
        if (!isCancelled) setPoError(getErrorMessage(error))
      } finally {
        if (!isCancelled) setIsPoLoading(false)
      }
    }

    void fetchPurchaseOrders()
    return () => {
      isCancelled = true
    }
  }, [open, supplier, poPage, poPageSize])

  useEffect(() => {
    if (!open || !supplier) return
    let isCancelled = false

    const fetchPayments = async () => {
      setIsPaymentLoading(true)
      setPaymentError(null)
      try {
        const response = await supplierService.getPayments(supplier.id, paymentPage, paymentPageSize)
        if (isCancelled) return
        setPayments(response.data.data.content)
        setPaymentTotal(response.data.data.totalElements)
      } catch (error) {
        if (!isCancelled) setPaymentError(getErrorMessage(error))
      } finally {
        if (!isCancelled) setIsPaymentLoading(false)
      }
    }

    void fetchPayments()
    return () => {
      isCancelled = true
    }
  }, [open, supplier, paymentPage, paymentPageSize])

  const poColumns: DataColumn<SupplierPurchaseOrderSummary>[] = [
    {
      key: 'code',
      title: 'Mã phiếu',
      width: 170,
      render: (order) => <span className='sb-mono text-text-strong font-medium'>{order.code}</span>
    },
    {
      key: 'date',
      title: 'Ngày nhập',
      width: 120,
      render: (order) => <DateText value={order.date} />
    },
    {
      key: 'status',
      title: 'Trạng thái',
      width: 120,
      render: (order) => {
        const meta = SUPPLIER_PO_STATUS_META[order.status]
        return <Badge tone={meta.tone}>{meta.label}</Badge>
      }
    },
    {
      key: 'totalAmount',
      title: 'Tổng tiền',
      width: 140,
      align: 'num',
      render: (order) => <Money value={Number(order.totalAmount)} />
    },
    {
      key: 'paidAmount',
      title: 'Đã trả',
      width: 140,
      align: 'num',
      render: (order) => <Money value={Number(order.paidAmount)} />
    },
    {
      key: 'paymentStatus',
      title: 'Thanh toán',
      width: 140,
      render: (order) => (
        <StatusBadge
          kind='purchase'
          status={order.paymentStatus}
          label={SUPPLIER_PAYMENT_STATUS_META[order.paymentStatus].label}
        />
      )
    },
    {
      key: 'actions',
      title: 'Thao tác',
      width: 72,
      align: 'right',
      render: (order) => (
        <IconButton icon='eye' label='Xem chi tiết phiếu nhập' size='sm' onClick={() => setDetailOrder(order)} />
      )
    }
  ]

  const paymentColumns: DataColumn<SupplierPayment>[] = [
    {
      key: 'code',
      title: 'Mã phiếu chi',
      width: 160,
      render: (payment) => <span className='sb-mono text-text-strong font-medium'>{payment.code}</span>
    },
    {
      key: 'paymentDate',
      title: 'Ngày trả',
      width: 120,
      render: (payment) => <DateText value={payment.paymentDate} />
    },
    {
      key: 'amount',
      title: 'Số tiền',
      width: 150,
      align: 'num',
      render: (payment) => <Money value={Number(payment.amount)} tone='negative' strong />
    },
    {
      key: 'paymentMethod',
      title: 'Hình thức',
      width: 130,
      render: (payment) => (
        <StatusBadge
          kind='payment'
          status={payment.paymentMethod}
          label={SUPPLIER_PAYMENT_METHOD_META[payment.paymentMethod]}
        />
      )
    },
    {
      key: 'kind',
      title: 'Loại',
      width: 150,
      render: (payment) => {
        const meta = SUPPLIER_PAYMENT_KIND_META[payment.kind]
        return <Tag tone={meta.tone}>{meta.label}</Tag>
      }
    },
    {
      key: 'note',
      title: 'Ghi chú',
      render: (payment) => payment.note || <span className='text-text-muted'>—</span>
    },
    {
      key: 'actions',
      title: 'Thao tác',
      width: 72,
      align: 'right',
      render: (payment) => (
        <IconButton icon='eye' label='Xem chi tiết phiếu chi' size='sm' onClick={() => setDetailPayment(payment)} />
      )
    }
  ]

  return (
    <Dialog
      open={open}
      size='xl'
      icon='history'
      title='Lịch sử nhà cung cấp'
      description={supplier ? `${supplier.name} · ${supplier.code}` : 'Phiếu nhập và phiếu chi'}
      onClose={onCancel}
    >
      <div className='flex flex-col gap-4'>
        <Tabs
          value={activeTab}
          onChange={(value) => setActiveTab(value as HistoryTab)}
          tabs={[
            { value: 'purchase-orders', label: 'Phiếu nhập', count: poTotal },
            { value: 'payments', label: 'Phiếu chi', count: paymentTotal }
          ]}
        />

        {activeTab === 'purchase-orders' ? (
          poError ? (
            <Alert tone='danger' title='Không tải được lịch sử phiếu nhập'>
              {poError}
            </Alert>
          ) : (
            <div className='rounded-card border-border-subtle overflow-hidden border'>
              <DataTable<SupplierPurchaseOrderSummary>
                layout='fit'
                rowKey='id'
                columns={poColumns}
                rows={purchaseOrders}
                loading={isPoLoading}
                stickyHeader={false}
                empty={<StateView compact kind='empty' title='Nhà cung cấp chưa có phiếu nhập nào' />}
              />
              <div className='border-border-subtle border-t px-[18px] py-3'>
                <Pagination
                  page={poPage + 1}
                  pageSize={poPageSize}
                  total={poTotal}
                  unit='phiếu'
                  onChange={(nextPage) => setPoPage(nextPage - 1)}
                  // Đổi số dòng thì quay về trang đầu, như Table cũ
                  onPageSizeChange={(nextSize) => {
                    setPoPage(0)
                    setPoPageSize(nextSize)
                  }}
                />
              </div>
            </div>
          )
        ) : paymentError ? (
          <Alert tone='danger' title='Không tải được lịch sử thanh toán'>
            {paymentError}
          </Alert>
        ) : (
          <div className='rounded-card border-border-subtle overflow-hidden border'>
            <DataTable<SupplierPayment>
              layout='fit'
              rowKey='id'
              columns={paymentColumns}
              rows={payments}
              loading={isPaymentLoading}
              stickyHeader={false}
              empty={<StateView compact kind='empty' title='Nhà cung cấp chưa có phiếu chi nào' />}
            />
            <div className='border-border-subtle border-t px-[18px] py-3'>
              <Pagination
                page={paymentPage + 1}
                pageSize={paymentPageSize}
                total={paymentTotal}
                unit='phiếu'
                onChange={(nextPage) => setPaymentPage(nextPage - 1)}
                onPageSizeChange={(nextSize) => {
                  setPaymentPage(0)
                  setPaymentPageSize(nextSize)
                }}
              />
            </div>
          </div>
        )}

        {/* Hộp chi tiết mở chồng lên: Esc chỉ đóng lớp trên cùng là hộp chi tiết */}
        <PurchaseOrderDetailModal
          open={Boolean(detailOrder)}
          orderId={detailOrder?.id ?? null}
          orderCode={detailOrder?.code}
          onCancel={() => setDetailOrder(null)}
        />

        <SupplierPaymentDetailModal
          open={Boolean(detailPayment)}
          paymentId={detailPayment?.id ?? null}
          paymentCode={detailPayment?.code}
          onCancel={() => setDetailPayment(null)}
        />
      </div>
    </Dialog>
  )
}

export default SupplierHistoryModal
