import { useEffect, useState, type FormEvent } from 'react'
import dayjs from 'dayjs'
import { Button, Combobox, DateRangePicker, Field, FilterBar, Select, type DateRange } from '@/shared/design-system'
import type { Customer } from '@/shared/types/customer.type'
import type { InvoiceListFilters, InvoicePaymentMethod, InvoiceType } from '@/shared/types/invoice.type'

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

const TYPE_OPTIONS: { value: InvoiceType; label: string }[] = [
  { value: 'SALE', label: 'Bán hàng' },
  { value: 'RETURN', label: 'Trả hàng' }
]

const EMPTY_RANGE: DateRange = [null, null]

const customerLabel = (customer: Customer) => (customer.phone ? `${customer.name} · ${customer.phone}` : customer.name)

// `to` là mốc loại trừ nên khi hiển thị phải lùi 1 ngày để đúng khoảng người dùng đã chọn
const toRange = (from?: string, to?: string): DateRange =>
  from ? [dayjs(from), dayjs(to ?? from).subtract(1, 'day')] : EMPTY_RANGE

const sameDay = (a: DateRange[number], b: DateRange[number]) => (a && b ? a.isSame(b, 'day') : a === b)

const InvoiceToolbar = ({
  filters,
  customers,
  isCustomerLoading,
  total,
  onCustomerSearch,
  onChange,
  onReset
}: InvoiceToolbarProps) => {
  // Khoảng đang nhập: có thể mới có một đầu (chưa lọc) nên giữ riêng, không suy ra hết từ filters
  const [range, setRange] = useState<DateRange>(() => toRange(filters.from, filters.to))
  // Tăng khi "Xóa lọc" để ô ngày bỏ cả chữ gõ sai (giá trị vẫn là null nên ô không tự biết mà xóa)
  const [dateResetKey, setDateResetKey] = useState(0)
  const [hasDateText, setHasDateText] = useState(false)
  // Giữ khách đã chọn để ô vẫn hiện tên khi danh sách gợi ý đổi theo từ khóa tìm kiếm
  const [pickedCustomer, setPickedCustomer] = useState<Customer | null>(null)

  // Bộ lọc đổi từ ngoài thì đồng bộ lại; đang nhập dở một đầu khi chưa lọc theo ngày thì giữ nguyên
  useEffect(() => {
    setRange((current) => {
      if (!filters.from && !(current[0] && current[1])) return current
      const next = toRange(filters.from, filters.to)
      return sameDay(current[0], next[0]) && sameDay(current[1], next[1]) ? current : next
    })
  }, [filters.from, filters.to])

  const handleRangeChange = (dates: DateRange) => {
    setRange(dates)
    if (!dates[0] || !dates[1]) {
      if (filters.from || filters.to) onChange({ from: undefined, to: undefined })
      return
    }
    onChange({
      from: dates[0].startOf('day').toISOString(),
      to: dates[1].add(1, 'day').startOf('day').toISOString()
    })
  }

  // Theo dõi chữ trong hai ô ngày để bật "Xóa lọc" cả khi người dùng mới gõ dở hoặc gõ sai
  const handleDateInput = (event: FormEvent<HTMLDivElement>) => {
    const inputs = Array.from(event.currentTarget.querySelectorAll('input'))
    setHasDateText(inputs.some((input) => input.value.trim() !== ''))
  }

  const selectedCustomer = filters.customerId
    ? pickedCustomer?.id === filters.customerId
      ? pickedCustomer
      : (customers.find((customer) => customer.id === filters.customerId) ?? null)
    : null

  const hasFilter = Boolean(filters.from || filters.customerId || filters.paymentMethod || filters.type)

  const handleReset = () => {
    setRange(EMPTY_RANGE)
    setDateResetKey((key) => key + 1)
    setHasDateText(false)
    setPickedCustomer(null)
    onReset()
  }

  return (
    <FilterBar
      resultLabel={`${total} hóa đơn`}
      actions={
        <Button variant='ghost' size='sm' icon='undo' onClick={handleReset} disabled={!hasFilter && !hasDateText}>
          Xóa lọc
        </Button>
      }
    >
      <Field label='Khoảng thời gian' className='min-w-[320px] flex-1'>
        <div onInput={handleDateInput}>
          <DateRangePicker value={range} onChange={handleRangeChange} resetKey={dateResetKey} />
        </div>
      </Field>

      <Field label='Khách hàng' className='w-full sm:w-64'>
        <Combobox<Customer>
          aria-label='Khách hàng'
          value={selectedCustomer}
          onChange={(customer) => {
            setPickedCustomer(customer)
            onChange({ customerId: customer?.id })
          }}
          options={customers}
          getLabel={customerLabel}
          getKey={(customer) => customer.id}
          onSearch={onCustomerSearch}
          loading={isCustomerLoading}
          placeholder='Tất cả khách hàng'
        />
      </Field>

      <Field label='Loại hóa đơn' htmlFor='invoice-filter-type' className='w-full sm:w-44'>
        <Select
          id='invoice-filter-type'
          value={filters.type ?? ''}
          onChange={(event) => {
            const type = (event.target.value || undefined) as InvoiceType | undefined
            // Phiếu trả hàng không có hình thức thanh toán nên bỏ luôn điều kiện này
            onChange({ type, ...(type === 'RETURN' ? { paymentMethod: undefined } : {}) })
          }}
          placeholder='Tất cả loại'
          options={TYPE_OPTIONS}
        />
      </Field>

      <Field label='Thanh toán' htmlFor='invoice-filter-payment' className='w-full sm:w-48'>
        <Select
          id='invoice-filter-payment'
          value={filters.paymentMethod ?? ''}
          onChange={(event) =>
            onChange({ paymentMethod: (event.target.value || undefined) as InvoicePaymentMethod | undefined })
          }
          placeholder={filters.type === 'RETURN' ? 'Không áp dụng' : 'Tất cả hình thức'}
          disabled={filters.type === 'RETURN'}
          options={PAYMENT_OPTIONS}
        />
      </Field>
    </FilterBar>
  )
}

export default InvoiceToolbar
