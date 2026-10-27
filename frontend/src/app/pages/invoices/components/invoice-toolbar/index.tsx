import { Button, DatePicker, Flex, Select, Tag, Typography } from 'antd'
import { UndoOutlined } from '@ant-design/icons'
import dayjs, { type Dayjs } from 'dayjs'
import type { Customer } from '@/shared/types/customer.type'
import type { InvoiceListFilters, InvoicePaymentMethod } from '@/shared/types/invoice.type'

const { RangePicker } = DatePicker

interface InvoiceToolbarProps {
  filters: InvoiceListFilters
  customers: Customer[]
  isCustomerLoading: boolean
  total: number
  onCustomerSearch: (keyword: string) => void
  onChange: (patch: Partial<InvoiceListFilters>) => void
  onReset: () => void
}

const PAYMENT_OPTIONS: { value: InvoicePaymentMethod; label: string }[] = [
  { value: 'CASH', label: 'Tiền mặt' },
  { value: 'TRANSFER', label: 'Chuyển khoản' }
]

const InvoiceToolbar = ({
  filters,
  customers,
  isCustomerLoading,
  total,
  onCustomerSearch,
  onChange,
  onReset
}: InvoiceToolbarProps) => {
  // `to` là mốc loại trừ nên khi hiển thị phải lùi 1 ngày để đúng khoảng người dùng đã chọn
  const rangeValue: [Dayjs, Dayjs] | null = filters.from
    ? [dayjs(filters.from), dayjs(filters.to ?? filters.from).subtract(1, 'day')]
    : null

  const handleRangeChange = (dates: [Dayjs | null, Dayjs | null] | null) => {
    if (!dates?.[0] || !dates[1]) {
      onChange({ from: undefined, to: undefined })
      return
    }
    onChange({
      from: dates[0].startOf('day').toISOString(),
      to: dates[1].add(1, 'day').startOf('day').toISOString()
    })
  }

  const hasFilter = Boolean(filters.from || filters.customerId || filters.paymentMethod)

  return (
    <div className='flex flex-wrap items-end justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm'>
      <Flex gap={12} wrap className='min-w-0 flex-1'>
        <div className='min-w-[260px] flex-1'>
          <Typography.Text className='mb-1.5 block text-xs font-medium text-slate-500'>
            Khoảng thời gian
          </Typography.Text>
          <RangePicker
            className='w-full'
            format='DD/MM/YYYY'
            value={rangeValue}
            onChange={handleRangeChange}
            allowClear
            placeholder={['Từ ngày', 'Đến ngày']}
          />
        </div>

        <div className='w-full sm:w-64'>
          <Typography.Text className='mb-1.5 block text-xs font-medium text-slate-500'>Khách hàng</Typography.Text>
          <Select<number>
            allowClear
            showSearch
            filterOption={false}
            value={filters.customerId}
            onChange={(value) => onChange({ customerId: value })}
            onSearch={onCustomerSearch}
            loading={isCustomerLoading}
            placeholder='Tất cả khách hàng'
            className='w-full'
            options={customers.map((customer) => ({
              value: customer.id,
              label: customer.phone ? `${customer.name} · ${customer.phone}` : customer.name
            }))}
          />
        </div>

        <div className='w-full sm:w-48'>
          <Typography.Text className='mb-1.5 block text-xs font-medium text-slate-500'>Thanh toán</Typography.Text>
          <Select<InvoicePaymentMethod>
            allowClear
            value={filters.paymentMethod}
            onChange={(value) => onChange({ paymentMethod: value })}
            placeholder='Tất cả hình thức'
            className='w-full'
            options={PAYMENT_OPTIONS}
          />
        </div>
      </Flex>

      <Flex align='center' gap={8}>
        <Tag className='!mr-0' color='blue'>
          {total} hóa đơn
        </Tag>
        <Button icon={<UndoOutlined />} onClick={onReset} disabled={!hasFilter}>
          Xóa lọc
        </Button>
      </Flex>
    </div>
  )
}

export default InvoiceToolbar
