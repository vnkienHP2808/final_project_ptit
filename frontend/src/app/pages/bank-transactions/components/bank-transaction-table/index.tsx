import {
  DataTable,
  DateText,
  IconButton,
  Money,
  Pagination,
  StateView,
  StatusBadge,
  Tag,
  type DataColumn
} from '@/shared/design-system'
import type { BankTransactionSummary } from '@/shared/types/bank-transaction.type'
import { isResolvableStatus, transactionLabel } from '../../bank-transaction.util'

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
  const columns: DataColumn<BankTransactionSummary>[] = [
    {
      key: 'referenceCode',
      title: 'Mã giao dịch',
      width: 190,
      render: (transaction) => (
        <div className='min-w-0'>
          <div className='sb-mono text-text-strong truncate font-semibold'>{transactionLabel(transaction)}</div>
          <div className='text-text-muted mt-0.5 truncate text-xs'>
            {transaction.accountNumber || 'Chưa rõ tài khoản'}
          </div>
        </div>
      )
    },
    {
      key: 'bankTime',
      title: 'Thời gian',
      width: 150,
      render: (transaction) => <DateText value={transaction.bankTime} mode='datetime' className='text-text-secondary' />
    },
    {
      key: 'amount',
      title: 'Số tiền',
      width: 145,
      align: 'num',
      render: (transaction) => <Money value={Number(transaction.amount)} tone='auto' strong />
    },
    {
      key: 'content',
      title: 'Nội dung chuyển khoản',
      width: 300,
      render: (transaction) => (
        <div className='min-w-0'>
          <div
            className='text-text-secondary max-w-[280px] truncate text-sm'
            title={transaction.content || 'Không có nội dung'}
          >
            {transaction.content || '—'}
          </div>
          <div className='text-text-muted mt-0.5 text-xs'>
            Mã thanh toán: <span className='sb-mono'>{transaction.paymentCode || '—'}</span>
          </div>
        </div>
      )
    },
    {
      key: 'invoice',
      title: 'Hóa đơn',
      width: 110,
      render: (transaction) =>
        transaction.invoiceId ? (
          <Tag tone='info'>HĐ #{transaction.invoiceId}</Tag>
        ) : (
          <span className='text-text-muted text-xs'>Chưa gán</span>
        )
    },
    {
      key: 'status',
      title: 'Trạng thái',
      width: 145,
      render: (transaction) => <StatusBadge kind='bank' status={transaction.status} />
    },
    {
      key: 'actions',
      title: 'Thao tác',
      width: 100,
      align: 'right',
      render: (transaction) => (
        <IconButton
          icon='eye'
          label={isResolvableStatus(transaction.status) ? 'Xem chi tiết và xử lý' : 'Xem chi tiết'}
          size='sm'
          loading={loadingTransactionId === transaction.id}
          onClick={() => onDetail(transaction)}
        />
      )
    }
  ]

  return (
    <>
      <DataTable<BankTransactionSummary>
        layout='fit'
        rowKey='id'
        columns={columns}
        rows={data}
        loading={isLoading}
        empty={
          <StateView
            kind='empty'
            compact
            title='Chưa có giao dịch nào phù hợp bộ lọc'
            description='Giao dịch sẽ xuất hiện khi SePay gửi webhook hoặc khi nạp dữ liệu mẫu.'
          />
        }
      />
      <div className='border-border-subtle border-t px-[18px] py-3'>
        <Pagination
          page={page + 1}
          pageSize={pageSize}
          total={total}
          unit='giao dịch'
          onChange={(nextPage) => onPageChange(nextPage, pageSize)}
          onPageSizeChange={(nextSize) => onPageChange(1, nextSize)}
        />
      </div>
    </>
  )
}

export default BankTransactionTable
