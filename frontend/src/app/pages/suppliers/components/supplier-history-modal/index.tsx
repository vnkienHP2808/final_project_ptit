import { useEffect, useState } from 'react'
import { Alert, Button, Empty, Flex, Modal, Table, Tabs, Tag, Tooltip, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { EyeOutlined, HistoryOutlined } from '@ant-design/icons'
import supplierService from '@/shared/services/supplier.service'
import type { SupplierPayment, SupplierPurchaseOrderSummary, SupplierRef } from '@/shared/types/supplier.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { formatCurrency } from '@/shared/utils/number.util'
import PurchaseOrderDetailModal from '../../../purchase-orders/components/purchase-order-detail-modal'
import SupplierPaymentDetailModal from '../supplier-payment-detail-modal'
import {
  formatSupplierDate,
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

const SupplierHistoryModal = ({ open, supplier, onCancel }: SupplierHistoryModalProps) => {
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

  const poColumns: ColumnsType<SupplierPurchaseOrderSummary> = [
    {
      title: 'Mã phiếu',
      dataIndex: 'code',
      key: 'code',
      width: 170,
      render: (code: string) => (
        <Typography.Text strong className='text-slate-800'>
          {code}
        </Typography.Text>
      )
    },
    {
      title: 'Ngày nhập',
      dataIndex: 'date',
      key: 'date',
      width: 120,
      render: (date: string) => formatSupplierDate(date)
    },
    {
      title: 'Trạng thái',
      dataIndex: 'status',
      key: 'status',
      width: 120,
      render: (status: SupplierPurchaseOrderSummary['status']) => {
        const meta = SUPPLIER_PO_STATUS_META[status]
        return <Tag color={meta.color}>{meta.label}</Tag>
      }
    },
    {
      title: 'Tổng tiền',
      dataIndex: 'totalAmount',
      key: 'totalAmount',
      width: 140,
      align: 'right',
      render: (amount: number) => formatCurrency(Number(amount))
    },
    {
      title: 'Đã trả',
      dataIndex: 'paidAmount',
      key: 'paidAmount',
      width: 140,
      align: 'right',
      render: (amount: number) => formatCurrency(Number(amount))
    },
    {
      title: 'Thanh toán',
      dataIndex: 'paymentStatus',
      key: 'paymentStatus',
      width: 130,
      render: (status: SupplierPurchaseOrderSummary['paymentStatus']) => {
        const meta = SUPPLIER_PAYMENT_STATUS_META[status]
        return <Tag color={meta.color}>{meta.label}</Tag>
      }
    },
    {
      title: 'Thao tác',
      key: 'actions',
      width: 80,
      align: 'right',
      render: (_, order) => (
        <Tooltip title='Xem chi tiết phiếu nhập'>
          <Button
            type='text'
            icon={<EyeOutlined />}
            onClick={() => setDetailOrder(order)}
            aria-label='Xem chi tiết phiếu nhập'
          />
        </Tooltip>
      )
    }
  ]

  const paymentColumns: ColumnsType<SupplierPayment> = [
    {
      title: 'Mã phiếu chi',
      dataIndex: 'code',
      key: 'code',
      width: 160,
      render: (code: string) => (
        <Typography.Text strong className='text-slate-800'>
          {code}
        </Typography.Text>
      )
    },
    {
      title: 'Ngày trả',
      dataIndex: 'paymentDate',
      key: 'paymentDate',
      width: 120,
      render: (date: string) => formatSupplierDate(date)
    },
    {
      title: 'Số tiền',
      dataIndex: 'amount',
      key: 'amount',
      width: 150,
      align: 'right',
      render: (amount: number) => <span className='font-medium text-rose-600'>{formatCurrency(Number(amount))}</span>
    },
    {
      title: 'Hình thức',
      dataIndex: 'paymentMethod',
      key: 'paymentMethod',
      width: 130,
      render: (method: SupplierPayment['paymentMethod']) => SUPPLIER_PAYMENT_METHOD_META[method]
    },
    {
      title: 'Loại',
      dataIndex: 'kind',
      key: 'kind',
      width: 150,
      render: (kind: SupplierPayment['kind']) => {
        const meta = SUPPLIER_PAYMENT_KIND_META[kind]
        return <Tag color={meta.color}>{meta.label}</Tag>
      }
    },
    {
      title: 'Ghi chú',
      dataIndex: 'note',
      key: 'note',
      render: (note: string | null) => note || <span className='text-slate-400'>—</span>
    },
    {
      title: 'Thao tác',
      key: 'actions',
      width: 80,
      align: 'right',
      fixed: 'right',
      render: (_, payment) => (
        <Tooltip title='Xem chi tiết phiếu chi'>
          <Button
            type='text'
            icon={<EyeOutlined />}
            onClick={() => setDetailPayment(payment)}
            aria-label='Xem chi tiết phiếu chi'
          />
        </Tooltip>
      )
    }
  ]

  return (
    <Modal
      open={open}
      onCancel={onCancel}
      footer={null}
      width={1040}
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-9 rounded-xl bg-emerald-50 text-emerald-600'>
            <HistoryOutlined />
          </Flex>
          <div>
            <div className='text-base font-semibold'>Lịch sử nhà cung cấp</div>
            <div className='text-xs font-normal text-slate-500'>
              {supplier ? `${supplier.name} · ${supplier.code}` : 'Phiếu nhập và phiếu chi'}
            </div>
          </div>
        </Flex>
      }
    >
      <Tabs
        className='mt-2'
        items={[
          {
            key: 'purchase-orders',
            label: `Phiếu nhập (${poTotal})`,
            children: poError ? (
              <Alert type='error' showIcon message='Không tải được lịch sử phiếu nhập' description={poError} />
            ) : (
              <Table<SupplierPurchaseOrderSummary>
                rowKey='id'
                columns={poColumns}
                dataSource={purchaseOrders}
                loading={isPoLoading}
                scroll={{ x: 900 }}
                locale={{
                  emptyText: (
                    <Empty
                      image={Empty.PRESENTED_IMAGE_SIMPLE}
                      description={<span className='text-slate-500'>Nhà cung cấp chưa có phiếu nhập nào</span>}
                    />
                  )
                }}
                pagination={{
                  current: poPage + 1,
                  pageSize: poPageSize,
                  total: poTotal,
                  showSizeChanger: true,
                  pageSizeOptions: [10, 20, 50],
                  showTotal: (count, range) => `${range[0]}–${range[1]} trong ${count} phiếu`,
                  onChange: (nextPage, nextSize) => {
                    setPoPage(nextSize !== poPageSize ? 0 : nextPage - 1)
                    setPoPageSize(nextSize)
                  },
                  className: '!mb-0 !mt-4'
                }}
              />
            )
          },
          {
            key: 'payments',
            label: `Phiếu chi (${paymentTotal})`,
            children: paymentError ? (
              <Alert type='error' showIcon message='Không tải được lịch sử thanh toán' description={paymentError} />
            ) : (
              <Table<SupplierPayment>
                rowKey='id'
                columns={paymentColumns}
                dataSource={payments}
                loading={isPaymentLoading}
                scroll={{ x: 850 }}
                locale={{
                  emptyText: (
                    <Empty
                      image={Empty.PRESENTED_IMAGE_SIMPLE}
                      description={<span className='text-slate-500'>Nhà cung cấp chưa có phiếu chi nào</span>}
                    />
                  )
                }}
                pagination={{
                  current: paymentPage + 1,
                  pageSize: paymentPageSize,
                  total: paymentTotal,
                  showSizeChanger: true,
                  pageSizeOptions: [10, 20, 50],
                  showTotal: (count, range) => `${range[0]}–${range[1]} trong ${count} phiếu`,
                  onChange: (nextPage, nextSize) => {
                    setPaymentPage(nextSize !== paymentPageSize ? 0 : nextPage - 1)
                    setPaymentPageSize(nextSize)
                  },
                  className: '!mb-0 !mt-4'
                }}
              />
            )
          }
        ]}
      />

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
    </Modal>
  )
}

export default SupplierHistoryModal
