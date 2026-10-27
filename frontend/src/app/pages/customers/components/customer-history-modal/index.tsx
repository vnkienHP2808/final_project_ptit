import { useEffect, useState } from 'react'
import { Alert, Button, Descriptions, Empty, Flex, Modal, Table, Tag, Tooltip, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { EyeOutlined, HistoryOutlined } from '@ant-design/icons'
import customerService from '@/shared/services/customer.service'
import type { Customer, CustomerInvoiceHistory, CustomerInvoiceSummary } from '@/shared/types/customer.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { formatCurrency } from '@/shared/utils/number.util'
import { formatCustomerDate, INVOICE_PAYMENT_META, INVOICE_STATUS_META, INVOICE_TYPE_META } from '../../customer.util'
import CustomerInvoiceDetailModal from '../customer-invoice-detail-modal'

interface CustomerHistoryModalProps {
  open: boolean
  customer: Customer | null
  onCancel: () => void
}

const CustomerHistoryModal = ({ open, customer, onCancel }: CustomerHistoryModalProps) => {
  const [history, setHistory] = useState<CustomerInvoiceHistory | null>(null)
  const [page, setPage] = useState(0)
  const [pageSize, setPageSize] = useState(10)
  const [isLoading, setIsLoading] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [detailInvoiceId, setDetailInvoiceId] = useState<number | null>(null)

  // Mỗi khách mở lịch sử thì bắt đầu từ trang đầu
  useEffect(() => {
    if (open) {
      setPage(0)
      setPageSize(10)
      setHistory(null)
      setLoadError(null)
      setDetailInvoiceId(null)
    }
  }, [open, customer?.id])

  useEffect(() => {
    if (!open || !customer) return
    let isCancelled = false

    const fetchHistory = async () => {
      setIsLoading(true)
      setLoadError(null)
      try {
        const response = await customerService.getInvoices(customer.id, page, pageSize)
        if (!isCancelled) setHistory(response.data.data)
      } catch (error) {
        if (!isCancelled) setLoadError(getErrorMessage(error))
      } finally {
        if (!isCancelled) setIsLoading(false)
      }
    }

    void fetchHistory()
    return () => {
      isCancelled = true
    }
  }, [open, customer, page, pageSize])

  const columns: ColumnsType<CustomerInvoiceSummary> = [
    {
      title: 'Mã hóa đơn',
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
      title: 'Thời gian',
      dataIndex: 'createdAt',
      key: 'createdAt',
      width: 150,
      render: (createdAt: string) => formatCustomerDate(createdAt)
    },
    {
      title: 'Loại',
      dataIndex: 'type',
      key: 'type',
      width: 110,
      render: (type: CustomerInvoiceSummary['type']) => {
        const meta = INVOICE_TYPE_META[type]
        return <Tag color={meta.color}>{meta.label}</Tag>
      }
    },
    {
      title: 'Thanh toán',
      dataIndex: 'paymentMethod',
      key: 'paymentMethod',
      width: 130,
      render: (method: CustomerInvoiceSummary['paymentMethod']) =>
        method ? INVOICE_PAYMENT_META[method] : <span className='text-slate-400'>—</span>
    },
    {
      title: 'Số món',
      dataIndex: 'itemCount',
      key: 'itemCount',
      width: 90,
      align: 'right'
    },
    {
      title: 'Tổng tiền',
      dataIndex: 'totalAmount',
      key: 'totalAmount',
      width: 140,
      align: 'right',
      render: (amount: number) => <span className='font-medium'>{formatCurrency(Number(amount))}</span>
    },
    {
      title: 'Trạng thái',
      dataIndex: 'status',
      key: 'status',
      width: 120,
      render: (status: CustomerInvoiceSummary['status']) => {
        const meta = INVOICE_STATUS_META[status]
        return <Tag color={meta.color}>{meta.label}</Tag>
      }
    },
    {
      title: 'Thao tác',
      key: 'actions',
      width: 72,
      align: 'right',
      fixed: 'right',
      render: (_, invoice) => (
        <Tooltip title='Xem chi tiết hóa đơn'>
          <Button
            type='text'
            icon={<EyeOutlined />}
            onClick={() => setDetailInvoiceId(invoice.invoiceId)}
            aria-label='Xem chi tiết hóa đơn'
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
      width={960}
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-9 rounded-xl bg-sky-50 text-sky-600'>
            <HistoryOutlined />
          </Flex>
          <div>
            <div className='text-base font-semibold'>Lịch sử hóa đơn</div>
            <div className='text-xs font-normal text-slate-500'>Các hóa đơn của khách, mới nhất hiển thị trước</div>
          </div>
        </Flex>
      }
    >
      <div className='mt-4 flex flex-col gap-4'>
        {customer && (
          <Descriptions
            size='small'
            column={2}
            bordered
            items={[
              { key: 'name', label: 'Khách hàng', children: customer.name },
              { key: 'code', label: 'Mã khách', children: customer.code },
              { key: 'phone', label: 'Điện thoại', children: customer.phone || '—' },
              { key: 'email', label: 'Email', children: customer.email || '—' }
            ]}
          />
        )}

        {loadError ? (
          <Alert type='error' showIcon message='Không tải được lịch sử hóa đơn' description={loadError} />
        ) : (
          <Table<CustomerInvoiceSummary>
            rowKey='invoiceId'
            columns={columns}
            dataSource={history?.invoices ?? []}
            loading={isLoading}
            scroll={{ x: 900 }}
            locale={{
              emptyText: (
                <Empty
                  image={Empty.PRESENTED_IMAGE_SIMPLE}
                  description={<span className='text-slate-500'>Khách hàng chưa có hóa đơn nào</span>}
                />
              )
            }}
            pagination={{
              current: page + 1,
              pageSize,
              total: history?.totalElements ?? 0,
              showSizeChanger: true,
              pageSizeOptions: [10, 20, 50],
              showTotal: (count, range) => `${range[0]}–${range[1]} trong ${count} hóa đơn`,
              onChange: (nextPage, nextSize) => {
                setPage(nextSize !== pageSize ? 0 : nextPage - 1)
                setPageSize(nextSize)
              },
              className: '!mb-0 !mt-4'
            }}
          />
        )}

        <CustomerInvoiceDetailModal
          open={Boolean(detailInvoiceId)}
          invoiceId={detailInvoiceId}
          onCancel={() => setDetailInvoiceId(null)}
        />
      </div>
    </Modal>
  )
}

export default CustomerHistoryModal
