import { useEffect, useState } from 'react'
import { Alert, Button, Descriptions, Flex, Modal, Spin, Table, Tag, Tooltip, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { DollarOutlined, EyeOutlined } from '@ant-design/icons'
import supplierService from '@/shared/services/supplier.service'
import type { SupplierPaymentAllocation, SupplierPaymentDetail } from '@/shared/types/supplier.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { formatCurrency } from '@/shared/utils/number.util'
import PurchaseOrderDetailModal from '../../../purchase-orders/components/purchase-order-detail-modal'
import {
  formatSupplierDate,
  formatSupplierDateTime,
  SUPPLIER_PAYMENT_KIND_META,
  SUPPLIER_PAYMENT_METHOD_META
} from '../../supplier.util'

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

  const columns: ColumnsType<SupplierPaymentAllocation> = [
    {
      title: 'Mã phiếu nhập',
      dataIndex: 'purchaseOrderCode',
      key: 'purchaseOrderCode',
      width: 190,
      render: (code: string) => (
        <Typography.Text strong className='text-slate-800'>
          {code}
        </Typography.Text>
      )
    },
    {
      title: 'Ngày nhập',
      dataIndex: 'purchaseOrderDate',
      key: 'purchaseOrderDate',
      width: 120,
      render: (date: string) => formatSupplierDate(date)
    },
    {
      title: 'Tổng tiền phiếu nhập',
      dataIndex: 'purchaseOrderTotalAmount',
      key: 'purchaseOrderTotalAmount',
      width: 170,
      align: 'right',
      render: (amount: number) => formatCurrency(Number(amount))
    },
    {
      title: 'Số tiền phân bổ',
      dataIndex: 'amount',
      key: 'amount',
      width: 160,
      align: 'right',
      render: (amount: number) => <span className='font-medium text-rose-600'>{formatCurrency(Number(amount))}</span>
    },
    {
      title: 'Thao tác',
      key: 'actions',
      width: 80,
      align: 'right',
      render: (_, allocation) => (
        <Tooltip title='Xem chi tiết phiếu nhập'>
          <Button
            type='text'
            icon={<EyeOutlined />}
            onClick={() => setDetailOrder(allocation)}
            aria-label='Xem chi tiết phiếu nhập'
          />
        </Tooltip>
      )
    }
  ]

  const totalAllocated = detail?.allocations.reduce((sum, item) => sum + Number(item.amount), 0) ?? 0

  return (
    <Modal
      open={open}
      onCancel={onCancel}
      width={820}
      footer={
        <Flex justify='flex-end'>
          <Button onClick={onCancel}>Đóng</Button>
        </Flex>
      }
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-9 rounded-xl bg-rose-50 text-rose-500'>
            <DollarOutlined />
          </Flex>
          <div>
            <div className='text-base font-semibold'>Chi tiết phiếu chi</div>
            <div className='text-xs font-normal text-slate-500'>
              {detail?.code ?? paymentCode ?? 'Thông tin phiếu chi nhà cung cấp'}
            </div>
          </div>
        </Flex>
      }
    >
      <div className='mt-4 flex flex-col gap-4'>
        {isLoading && !detail ? (
          <Flex justify='center' className='py-12'>
            <Spin />
          </Flex>
        ) : loadError ? (
          <Alert
            type='error'
            showIcon
            message='Không tải được chi tiết phiếu chi'
            description={loadError}
            action={
              <Button size='small' onClick={() => setReloadKey((key) => key + 1)}>
                Thử lại
              </Button>
            }
          />
        ) : detail ? (
          <>
            <Descriptions bordered size='small' column={2}>
              <Descriptions.Item label='Mã phiếu chi'>
                <Typography.Text strong>{detail.code}</Typography.Text>
              </Descriptions.Item>
              <Descriptions.Item label='Ngày trả'>{formatSupplierDate(detail.paymentDate)}</Descriptions.Item>
              <Descriptions.Item label='Nhà cung cấp'>{detail.supplierName}</Descriptions.Item>
              <Descriptions.Item label='Mã NCC'>{detail.supplierCode}</Descriptions.Item>
              <Descriptions.Item label='Số tiền'>
                <span className='font-semibold text-rose-600'>{formatCurrency(Number(detail.amount))}</span>
              </Descriptions.Item>
              <Descriptions.Item label='Hình thức'>
                {SUPPLIER_PAYMENT_METHOD_META[detail.paymentMethod]}
              </Descriptions.Item>
              <Descriptions.Item label='Loại'>
                <Tag color={SUPPLIER_PAYMENT_KIND_META[detail.kind].color}>
                  {SUPPLIER_PAYMENT_KIND_META[detail.kind].label}
                </Tag>
              </Descriptions.Item>
              <Descriptions.Item label='Người lập'>{detail.createdBy}</Descriptions.Item>
              <Descriptions.Item label='Thời điểm lập' span={2}>
                {formatSupplierDateTime(detail.createdAt)}
              </Descriptions.Item>
              <Descriptions.Item label='Ghi chú' span={2}>
                {detail.note || <span className='text-slate-400'>—</span>}
              </Descriptions.Item>
            </Descriptions>

            {detail.kind === 'OPENING' ? (
              <Alert
                type='info'
                showIcon
                message='Phiếu chi trả nợ đầu kỳ'
                description='Khoản trả này được trừ trực tiếp vào dư nợ đầu kỳ của nhà cung cấp, không phân bổ vào phiếu nhập nào.'
              />
            ) : (
              <div>
                <Typography.Text strong>Phân bổ vào phiếu nhập</Typography.Text>
                <Table<SupplierPaymentAllocation>
                  className='mt-2'
                  rowKey='purchaseOrderId'
                  columns={columns}
                  dataSource={detail.allocations}
                  pagination={false}
                  size='small'
                  scroll={{ x: 720 }}
                  locale={{ emptyText: 'Phiếu chi chưa có phân bổ nào' }}
                  summary={() =>
                    detail.allocations.length > 0 ? (
                      <Table.Summary.Row>
                        <Table.Summary.Cell index={0} colSpan={3}>
                          <Typography.Text strong>Tổng đã phân bổ</Typography.Text>
                        </Table.Summary.Cell>
                        <Table.Summary.Cell index={3} align='right'>
                          <Typography.Text strong className='text-rose-600'>
                            {formatCurrency(totalAllocated)}
                          </Typography.Text>
                        </Table.Summary.Cell>
                        <Table.Summary.Cell index={4} />
                      </Table.Summary.Row>
                    ) : null
                  }
                />
              </div>
            )}
          </>
        ) : null}
      </div>

      <PurchaseOrderDetailModal
        open={Boolean(detailOrder)}
        orderId={detailOrder?.purchaseOrderId ?? null}
        orderCode={detailOrder?.purchaseOrderCode}
        onCancel={() => setDetailOrder(null)}
      />
    </Modal>
  )
}

export default SupplierPaymentDetailModal
