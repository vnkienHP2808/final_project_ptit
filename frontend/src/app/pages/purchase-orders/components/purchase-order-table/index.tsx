import { Button, Card, Empty, Flex, Table, Tag, Tooltip, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import {
  CheckCircleOutlined,
  EditOutlined,
  EyeOutlined,
  InboxOutlined,
  PlusOutlined,
  StopOutlined
} from '@ant-design/icons'
import type { PurchaseOrderListItem } from '@/shared/types/purchase-order.type'
import { formatCurrency } from '@/shared/utils/number.util'
import {
  formatPurchaseOrderDate,
  PURCHASE_ORDER_PAYMENT_STATUS_META,
  PURCHASE_ORDER_STATUS_META
} from '../../purchase-order.util'

interface PurchaseOrderTableProps {
  data: PurchaseOrderListItem[]
  isLoading: boolean
  canWrite: boolean
  loadingActionId: number | null
  page: number
  pageSize: number
  total: number
  onPageChange: (page: number, size: number) => void
  onCreate: () => void
  onDetail: (order: PurchaseOrderListItem) => void
  onEdit: (order: PurchaseOrderListItem) => void
  onComplete: (order: PurchaseOrderListItem) => void
  onCancelOrder: (order: PurchaseOrderListItem) => void
}

const PurchaseOrderTable = ({
  data,
  isLoading,
  canWrite,
  loadingActionId,
  page,
  pageSize,
  total,
  onPageChange,
  onCreate,
  onDetail,
  onEdit,
  onComplete,
  onCancelOrder
}: PurchaseOrderTableProps) => {
  const columns: ColumnsType<PurchaseOrderListItem> = [
    {
      title: 'Mã phiếu',
      dataIndex: 'code',
      key: 'code',
      width: 145,
      render: (code: string) => (
        <Typography.Text strong className='text-slate-800'>
          {code}
        </Typography.Text>
      )
    },
    {
      title: 'Nhà cung cấp',
      key: 'supplier',
      render: (_, order) => (
        <div className='min-w-0'>
          <Typography.Text strong className='text-slate-800'>
            {order.nameSupplier}
          </Typography.Text>
          <div className='mt-0.5 text-xs text-slate-500'>{order.nameWarehouse}</div>
        </div>
      )
    },
    {
      title: 'Số hóa đơn NCC',
      dataIndex: 'supplierInvoiceNo',
      key: 'supplierInvoiceNo',
      width: 120,
      render: (invoiceNo: string | null) => invoiceNo || <span className='text-slate-400'>—</span>
    },
    {
      title: 'Ngày nhập',
      dataIndex: 'date',
      key: 'date',
      width: 105,
      render: (date: string) => formatPurchaseOrderDate(date)
    },
    {
      title: 'Tổng tiền',
      dataIndex: 'totalAmount',
      key: 'totalAmount',
      width: 130,
      align: 'right',
      render: (amount: number) => <span className='font-medium text-slate-800'>{formatCurrency(Number(amount))}</span>
    },
    {
      title: 'Đã trả',
      dataIndex: 'paidAmount',
      key: 'paidAmount',
      width: 115,
      align: 'right',
      render: (amount: number) => formatCurrency(Number(amount))
    },
    {
      title: 'Thanh toán',
      dataIndex: 'paymentStatus',
      key: 'paymentStatus',
      width: 115,
      render: (status: PurchaseOrderListItem['paymentStatus']) => {
        const meta = PURCHASE_ORDER_PAYMENT_STATUS_META[status]
        return <Tag color={meta.color}>{meta.label}</Tag>
      }
    },
    {
      title: 'Trạng thái',
      dataIndex: 'status',
      key: 'status',
      width: 105,
      render: (status: PurchaseOrderListItem['status']) => {
        const meta = PURCHASE_ORDER_STATUS_META[status]
        return <Tag color={meta.color}>{meta.label}</Tag>
      }
    },
    {
      title: 'Thao tác',
      key: 'actions',
      width: canWrite ? 160 : 64,
      align: 'right',
      fixed: 'right',
      render: (_, order) => {
        const isDraft = order.status === 'DRAFT'
        const isLoadingAction = loadingActionId === order.id

        return (
          <Flex justify='flex-end' gap={2}>
            <Tooltip title='Xem chi tiết'>
              <Button type='text' icon={<EyeOutlined />} onClick={() => onDetail(order)} aria-label='Xem chi tiết' />
            </Tooltip>
            {canWrite && isDraft && (
              <>
                <Tooltip title='Sửa phiếu nháp'>
                  <Button
                    type='text'
                    icon={<EditOutlined />}
                    loading={isLoadingAction}
                    onClick={() => onEdit(order)}
                    aria-label='Sửa phiếu nháp'
                  />
                </Tooltip>
                <Tooltip title='Chốt phiếu nhập'>
                  <Button
                    type='text'
                    className='text-emerald-600'
                    icon={<CheckCircleOutlined />}
                    loading={isLoadingAction}
                    onClick={() => onComplete(order)}
                    aria-label='Chốt phiếu nhập'
                  />
                </Tooltip>
                <Tooltip title='Hủy phiếu nháp'>
                  <Button
                    type='text'
                    danger
                    icon={<StopOutlined />}
                    loading={isLoadingAction}
                    onClick={() => onCancelOrder(order)}
                    aria-label='Hủy phiếu nháp'
                  />
                </Tooltip>
              </>
            )}
          </Flex>
        )
      }
    }
  ]

  return (
    <Card
      className='!rounded-2xl !border-slate-200/80 !shadow-sm'
      title={
        <Flex align='center' gap={8}>
          <InboxOutlined className='text-emerald-600' />
          <span>Danh sách phiếu nhập</span>
          <Tag className='!mr-0' color='green'>
            {total}
          </Tag>
        </Flex>
      }
    >
      <Table<PurchaseOrderListItem>
        rowKey='id'
        columns={columns}
        dataSource={data}
        loading={isLoading}
        scroll={{ x: 1000 }}
        locale={{
          emptyText: (
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description={
                <Flex vertical gap={8} align='center'>
                  <span className='text-slate-500'>Chưa có phiếu nhập nào phù hợp</span>
                  {canWrite && (
                    <Button type='primary' ghost icon={<PlusOutlined />} onClick={onCreate}>
                      Lập phiếu nhập đầu tiên
                    </Button>
                  )}
                </Flex>
              }
            />
          )
        }}
        pagination={{
          current: page + 1,
          pageSize,
          total,
          showSizeChanger: true,
          pageSizeOptions: [10, 20, 50],
          showTotal: (count, range) => `${range[0]}–${range[1]} trong ${count} phiếu`,
          onChange: onPageChange,
          className: '!mb-0 !mt-4'
        }}
      />
    </Card>
  )
}

export default PurchaseOrderTable
