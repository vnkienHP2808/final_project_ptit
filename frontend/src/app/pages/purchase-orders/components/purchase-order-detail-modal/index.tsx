import { useEffect, useState } from 'react'
import { Alert, Button, Descriptions, Flex, Modal, Spin, Table, Tag, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { FileSearchOutlined } from '@ant-design/icons'
import purchaseOrderService from '@/shared/services/purchase-order.service'
import type { PurchaseOrderDetail, PurchaseOrderItem, PurchaseOrderListItem } from '@/shared/types/purchase-order.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { formatCurrency } from '@/shared/utils/number.util'
import {
  formatPurchaseOrderDate,
  formatPurchaseQuantity,
  formatPurchaseRate,
  PURCHASE_ORDER_STATUS_META
} from '../../purchase-order.util'

interface PurchaseOrderDetailModalProps {
  open: boolean
  order: PurchaseOrderListItem | null
  onCancel: () => void
}

const PurchaseOrderDetailModal = ({ open, order, onCancel }: PurchaseOrderDetailModalProps) => {
  const [detail, setDetail] = useState<PurchaseOrderDetail | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    if (!open || !order) {
      setDetail(null)
      setLoadError(null)
      return
    }
    let isCancelled = false

    const fetchDetail = async () => {
      setIsLoading(true)
      setLoadError(null)
      try {
        const response = await purchaseOrderService.getDetail(order.id)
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
  }, [open, order, reloadKey])

  const columns: ColumnsType<PurchaseOrderItem> = [
    {
      title: 'SKU',
      dataIndex: 'sku',
      key: 'sku',
      width: 170,
      render: (sku: string) => (
        <Typography.Text strong className='text-slate-800'>
          {sku}
        </Typography.Text>
      )
    },
    {
      title: 'Số lượng',
      dataIndex: 'quantity',
      key: 'quantity',
      width: 110,
      align: 'right',
      render: (quantity: number) => formatPurchaseQuantity(Number(quantity))
    },
    {
      title: 'Đơn giá nhập',
      dataIndex: 'unitCost',
      key: 'unitCost',
      width: 150,
      align: 'right',
      render: (unitCost: number) => formatCurrency(Number(unitCost))
    },
    {
      title: 'VAT',
      dataIndex: 'taxRate',
      key: 'taxRate',
      width: 90,
      align: 'right',
      render: (taxRate: number) => formatPurchaseRate(Number(taxRate))
    },
    {
      title: 'Tiền thuế',
      dataIndex: 'taxAmount',
      key: 'taxAmount',
      width: 140,
      align: 'right',
      render: (taxAmount: number) => formatCurrency(Number(taxAmount))
    },
    {
      title: 'Thành tiền',
      dataIndex: 'lineTotal',
      key: 'lineTotal',
      width: 150,
      align: 'right',
      render: (lineTotal: number) => (
        <span className='font-medium text-slate-800'>{formatCurrency(Number(lineTotal))}</span>
      )
    }
  ]

  return (
    <Modal
      open={open}
      onCancel={onCancel}
      footer={null}
      width={960}
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-9 rounded-xl bg-emerald-50 text-emerald-600'>
            <FileSearchOutlined />
          </Flex>
          <div>
            <div className='text-base font-semibold'>Chi tiết phiếu nhập</div>
            <div className='text-xs font-normal text-slate-500'>
              {detail?.code ?? order?.code ?? 'Thông tin phiếu nhập hàng'}
            </div>
          </div>
        </Flex>
      }
    >
      <div className='mt-4 flex flex-col gap-4'>
        {isLoading ? (
          <Flex justify='center' className='py-12'>
            <Spin />
          </Flex>
        ) : loadError ? (
          <Alert
            type='error'
            showIcon
            message='Không tải được chi tiết phiếu nhập'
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
              <Descriptions.Item label='Nhà cung cấp'>{detail.supplierName}</Descriptions.Item>
              <Descriptions.Item label='Kho nhập'>{detail.warehouseName}</Descriptions.Item>
              <Descriptions.Item label='Ngày nhập'>{formatPurchaseOrderDate(detail.date)}</Descriptions.Item>
              <Descriptions.Item label='Trạng thái'>
                <Tag color={PURCHASE_ORDER_STATUS_META[detail.status].color}>
                  {PURCHASE_ORDER_STATUS_META[detail.status].label}
                </Tag>
              </Descriptions.Item>
              <Descriptions.Item label='Số hóa đơn NCC'>
                {order?.supplierInvoiceNo || <span className='text-slate-400'>—</span>}
              </Descriptions.Item>
              <Descriptions.Item label='Ngày đến hạn'>{formatPurchaseOrderDate(order?.dueDate)}</Descriptions.Item>
              <Descriptions.Item label='Ghi chú' span={2}>
                {detail.note || <span className='text-slate-400'>—</span>}
              </Descriptions.Item>
            </Descriptions>

            <Table<PurchaseOrderItem>
              rowKey={(_, index) => index ?? 0}
              columns={columns}
              dataSource={detail.items}
              pagination={false}
              size='small'
              scroll={{ x: 810 }}
              locale={{ emptyText: 'Phiếu nhập chưa có dòng hàng nào' }}
            />

            <Flex justify='flex-end'>
              <div className='w-full max-w-sm rounded-xl bg-slate-50 p-4'>
                <Flex justify='space-between' className='text-sm text-slate-600'>
                  <span>Tiền hàng</span>
                  <span>{formatCurrency(Number(detail.subtotal))}</span>
                </Flex>
                <Flex justify='space-between' className='mt-1 text-sm text-slate-600'>
                  <span>Thuế GTGT</span>
                  <span>{formatCurrency(Number(detail.taxAmount))}</span>
                </Flex>
                <Flex justify='space-between' className='mt-2 border-t border-slate-200 pt-2'>
                  <Typography.Text strong>Tổng cộng</Typography.Text>
                  <Typography.Text strong className='text-emerald-600'>
                    {formatCurrency(Number(detail.totalAmount))}
                  </Typography.Text>
                </Flex>
              </div>
            </Flex>
          </>
        ) : null}
      </div>
    </Modal>
  )
}

export default PurchaseOrderDetailModal
