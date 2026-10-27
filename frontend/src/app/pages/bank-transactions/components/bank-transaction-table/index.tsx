import { Button, Card, Empty, Flex, Table, Tag, Tooltip, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { BankOutlined, EyeOutlined } from '@ant-design/icons'
import type { BankTransactionSummary } from '@/shared/types/bank-transaction.type'
import { formatCurrency } from '@/shared/utils/number.util'
import {
  BANK_TRANSACTION_STATUS_META,
  formatBankTransactionTime,
  isResolvableStatus
} from '../../bank-transaction.util'

interface BankTransactionTableProps {
  data: BankTransactionSummary[]
  isLoading: boolean
  loadingTransactionId: number | null
  page: number
  pageSize: number
  total: number
  onPageChange: (page: number, size: number) => void
  onDetail: (transaction: BankTransactionSummary) => void
}

const BankTransactionTable = ({
  data,
  isLoading,
  loadingTransactionId,
  page,
  pageSize,
  total,
  onPageChange,
  onDetail
}: BankTransactionTableProps) => {
  const columns: ColumnsType<BankTransactionSummary> = [
    {
      title: 'Mã giao dịch',
      key: 'referenceCode',
      width: 170,
      render: (_, transaction) => (
        <div className='min-w-0'>
          <Typography.Text strong className='block truncate text-slate-800'>
            {transaction.referenceCode || `#${transaction.id}`}
          </Typography.Text>
          <div className='mt-0.5 truncate text-xs text-slate-400'>
            {transaction.accountNumber || 'Chưa rõ tài khoản'}
          </div>
        </div>
      )
    },
    {
      title: 'Thời gian',
      dataIndex: 'bankTime',
      key: 'bankTime',
      width: 145,
      render: (value: string | null) => (
        <span className='text-sm text-slate-600'>{formatBankTransactionTime(value)}</span>
      )
    },
    {
      title: 'Số tiền',
      dataIndex: 'amount',
      key: 'amount',
      width: 145,
      align: 'right',
      render: (value: number) => <span className='font-semibold text-emerald-700'>{formatCurrency(Number(value))}</span>
    },
    {
      title: 'Nội dung chuyển khoản',
      key: 'content',
      render: (_, transaction) => (
        <div className='min-w-0'>
          <Tooltip title={transaction.content || 'Không có nội dung'}>
            <div className='max-w-[280px] truncate text-sm text-slate-600'>{transaction.content || '—'}</div>
          </Tooltip>
          <div className='mt-0.5 text-xs text-slate-400'>Mã thanh toán: {transaction.paymentCode || '—'}</div>
        </div>
      )
    },
    {
      title: 'Hóa đơn',
      key: 'invoice',
      width: 110,
      render: (_, transaction) =>
        transaction.invoiceId ? (
          <Tag color='cyan' className='!mr-0'>
            HĐ #{transaction.invoiceId}
          </Tag>
        ) : (
          <span className='text-xs text-slate-400'>Chưa gán</span>
        )
    },
    {
      title: 'Trạng thái',
      key: 'status',
      width: 145,
      render: (_, transaction) => (
        <Tag color={BANK_TRANSACTION_STATUS_META[transaction.status].color}>
          {BANK_TRANSACTION_STATUS_META[transaction.status].label}
        </Tag>
      )
    },
    {
      title: 'Thao tác',
      key: 'actions',
      width: 100,
      align: 'right',
      render: (_, transaction) => (
        <Tooltip title={isResolvableStatus(transaction.status) ? 'Xem chi tiết và xử lý' : 'Xem chi tiết'}>
          <Button
            type='text'
            icon={<EyeOutlined />}
            loading={loadingTransactionId === transaction.id}
            onClick={() => onDetail(transaction)}
            aria-label='Xem chi tiết giao dịch'
          />
        </Tooltip>
      )
    }
  ]

  return (
    <Card
      className='!rounded-2xl !border-slate-200/80 !shadow-sm'
      title={
        <Flex align='center' gap={8}>
          <BankOutlined className='text-emerald-500' />
          <span>Lịch sử giao dịch ngân hàng</span>
          <Tag className='!mr-0' color='blue'>
            {total}
          </Tag>
        </Flex>
      }
    >
      <Table<BankTransactionSummary>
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
                <div className='flex flex-col gap-1'>
                  <span className='text-slate-500'>Chưa có giao dịch nào phù hợp bộ lọc</span>
                  <span className='text-xs text-slate-400'>
                    Giao dịch sẽ xuất hiện khi SePay gửi webhook hoặc khi nạp dữ liệu mẫu.
                  </span>
                </div>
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
          showTotal: (count, range) => `${range[0]}-${range[1]} trong ${count} giao dịch`,
          onChange: onPageChange,
          className: '!mb-0 !mt-4'
        }}
      />
    </Card>
  )
}

export default BankTransactionTable
