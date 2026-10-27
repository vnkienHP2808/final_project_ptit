import { Button, Card, Empty, Flex, Table, Tag, Tooltip, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import {
  CheckCircleOutlined,
  CloseCircleOutlined,
  EyeOutlined,
  FileTextOutlined,
  ShoppingCartOutlined
} from '@ant-design/icons'
import type { InvoiceSummary } from '@/shared/types/invoice.type'
import { formatCurrency } from '@/shared/utils/number.util'
import {
  formatInvoiceDateTime,
  INVOICE_PAYMENT_META,
  INVOICE_STATUS_META,
  INVOICE_TYPE_LABELS
} from '../../invoice.util'

interface InvoiceTableProps {
  data: InvoiceSummary[]
  isLoading: boolean
  loadingInvoiceId: number | null
  page: number
  pageSize: number
  total: number
  onPageChange: (page: number, size: number) => void
  onOpenPos: () => void
  onDetail: (invoice: InvoiceSummary) => void
  onConfirm: (id: number) => void
  onCancel: (id: number) => void
}

const InvoiceTable = ({
  data,
  isLoading,
  loadingInvoiceId,
  page,
  pageSize,
  total,
  onPageChange,
  onOpenPos,
  onDetail,
  onConfirm,
  onCancel
}: InvoiceTableProps) => {
  const columns: ColumnsType<InvoiceSummary> = [
    {
      title: 'Mã hóa đơn',
      key: 'code',
      width: 160,
      render: (_, invoice) => (
        <div>
          <Typography.Text strong className='text-slate-800'>
            {invoice.code}
          </Typography.Text>
          <div className='mt-1'>
            <Tag color={invoice.type === 'RETURN' ? 'volcano' : 'blue'} className='!mr-0'>
              {INVOICE_TYPE_LABELS[invoice.type]}
            </Tag>
          </div>
        </div>
      )
    },
    {
      title: 'Khách hàng',
      key: 'customer',
      render: (_, invoice) => (
        <div className='min-w-0'>
          <div className='truncate font-medium text-slate-700'>{invoice.customerName || 'Khách lẻ'}</div>
          <div className='text-xs text-slate-400'>{invoice.customerPhone || 'Chưa có SĐT'}</div>
        </div>
      )
    },
    {
      title: 'Kho',
      dataIndex: 'warehouseName',
      key: 'warehouseName',
      width: 150,
      render: (value: string) => <span className='text-sm text-slate-600'>{value}</span>
    },
    {
      title: 'Thanh toán',
      key: 'paymentMethod',
      width: 130,
      render: (_, invoice) => (
        <Tag color={INVOICE_PAYMENT_META[invoice.paymentMethod].color}>
          {INVOICE_PAYMENT_META[invoice.paymentMethod].label}
        </Tag>
      )
    },
    {
      title: 'Tổng tiền',
      key: 'totalAmount',
      width: 150,
      align: 'right',
      render: (_, invoice) => (
        <div>
          <div className='font-semibold text-slate-800'>{formatCurrency(Number(invoice.totalAmount))}</div>
          <div className='text-xs text-slate-400'>{formatCurrency(Number(invoice.taxAmount))} VAT</div>
        </div>
      )
    },
    {
      title: 'Trạng thái',
      key: 'status',
      width: 140,
      render: (_, invoice) => (
        <Tag color={INVOICE_STATUS_META[invoice.status].color}>{INVOICE_STATUS_META[invoice.status].label}</Tag>
      )
    },
    {
      title: 'Thời gian',
      dataIndex: 'createdAt',
      key: 'createdAt',
      width: 150,
      render: (value: string) => <span className='text-sm text-slate-600'>{formatInvoiceDateTime(value)}</span>
    },
    {
      title: 'Thao tác',
      key: 'actions',
      width: 150,
      align: 'right',
      render: (_, invoice) => {
        const canResolveTransfer = invoice.status === 'DRAFT' && invoice.paymentMethod === 'TRANSFER'

        return (
          <Flex justify='flex-end' gap={2}>
            <Tooltip title='Xem chi tiết / in hóa đơn'>
              <Button
                type='text'
                icon={<EyeOutlined />}
                loading={loadingInvoiceId === invoice.id}
                onClick={() => onDetail(invoice)}
                aria-label='Xem chi tiết hóa đơn'
              />
            </Tooltip>
            {canResolveTransfer && (
              <>
                <Tooltip title='Xác nhận đã nhận tiền'>
                  <Button
                    type='text'
                    icon={<CheckCircleOutlined className='text-emerald-600' />}
                    loading={loadingInvoiceId === invoice.id}
                    onClick={() => onConfirm(invoice.id)}
                    aria-label='Xác nhận đã nhận tiền chuyển khoản'
                  />
                </Tooltip>
                <Tooltip title='Hủy hóa đơn chờ chuyển khoản'>
                  <Button
                    type='text'
                    danger
                    icon={<CloseCircleOutlined />}
                    loading={loadingInvoiceId === invoice.id}
                    onClick={() => onCancel(invoice.id)}
                    aria-label='Hủy hóa đơn chờ chuyển khoản'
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
          <FileTextOutlined className='text-sky-500' />
          <span>Lịch sử bán hàng</span>
          <Tag className='!mr-0' color='blue'>
            {total}
          </Tag>
        </Flex>
      }
    >
      <Table<InvoiceSummary>
        rowKey='id'
        columns={columns}
        dataSource={data}
        loading={isLoading}
        scroll={{ x: 1080 }}
        locale={{
          emptyText: (
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description={
                <Flex vertical gap={8} align='center'>
                  <span className='text-slate-500'>Chưa có hóa đơn nào trong khoảng thời gian này</span>
                  <Button type='primary' ghost icon={<ShoppingCartOutlined />} onClick={onOpenPos}>
                    Bán đơn đầu tiên
                  </Button>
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
          showTotal: (count, range) => `${range[0]}-${range[1]} trong ${count} hóa đơn`,
          onChange: onPageChange,
          className: '!mb-0 !mt-4'
        }}
      />
    </Card>
  )
}

export default InvoiceTable
