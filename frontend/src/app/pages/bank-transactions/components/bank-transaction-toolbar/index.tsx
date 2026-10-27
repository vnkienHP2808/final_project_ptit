import { Button, DatePicker, Flex, Select, Tag, Typography } from 'antd'
import { UndoOutlined } from '@ant-design/icons'
import dayjs from 'dayjs'
import type { BankTransactionListFilters, BankTransactionStatus } from '@/shared/types/bank-transaction.type'
import { BANK_TRANSACTION_STATUS_META } from '../../bank-transaction.util'

interface BankTransactionToolbarProps {
  filters: BankTransactionListFilters
  total: number
  onChange: (patch: Partial<BankTransactionListFilters>) => void
  onReset: () => void
}

const STATUS_OPTIONS = (Object.keys(BANK_TRANSACTION_STATUS_META) as BankTransactionStatus[]).map((status) => ({
  value: status,
  label: BANK_TRANSACTION_STATUS_META[status].label
}))

const BankTransactionToolbar = ({ filters, total, onChange, onReset }: BankTransactionToolbarProps) => {
  const hasFilter = Boolean(filters.status || filters.date)

  return (
    <div className='flex flex-wrap items-end justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm'>
      <Flex gap={12} wrap className='min-w-0 flex-1'>
        <div className='w-full sm:w-56'>
          <Typography.Text className='mb-1.5 block text-xs font-medium text-slate-500'>Trạng thái</Typography.Text>
          <Select<BankTransactionStatus>
            allowClear
            value={filters.status}
            onChange={(value) => onChange({ status: value })}
            placeholder='Tất cả trạng thái'
            className='w-full'
            options={STATUS_OPTIONS}
          />
        </div>

        <div className='w-full sm:w-56'>
          <Typography.Text className='mb-1.5 block text-xs font-medium text-slate-500'>Ngày giao dịch</Typography.Text>
          <DatePicker
            className='w-full'
            format='DD/MM/YYYY'
            value={filters.date ? dayjs(filters.date) : null}
            onChange={(value) => onChange({ date: value ? value.format('YYYY-MM-DD') : undefined })}
            allowClear
            placeholder='Chọn một ngày'
          />
        </div>
      </Flex>

      <Flex align='center' gap={8}>
        <Tag className='!mr-0' color='blue'>
          {total} giao dịch
        </Tag>
        <Button icon={<UndoOutlined />} onClick={onReset} disabled={!hasFilter}>
          Xóa lọc
        </Button>
      </Flex>
    </div>
  )
}

export default BankTransactionToolbar
