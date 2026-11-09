import { useMemo, useRef, useState } from 'react'
import dayjs, { type Dayjs } from 'dayjs'
import { Button, DatePicker, Field, FilterBar, Select } from '@/shared/design-system'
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
  // Tăng khi "Xóa lọc" để ô ngày bỏ cả chữ gõ sai (giá trị vẫn là null nên ô không tự biết mà xóa)
  const [dateResetKey, setDateResetKey] = useState(0)
  const [dateError, setDateError] = useState<string | null>(null)
  // DatePicker gọi onChange(null) cho cả ô trống lẫn ô gõ sai, rồi mới gọi onInvalidChange.
  // Nên chỉ xóa lọc ngày khi onInvalidChange báo hợp lệ; gõ sai thì giữ nguyên lọc cũ.
  const pendingClear = useRef(false)

  const handleDateChange = (value: Dayjs | null) => {
    if (value) {
      pendingClear.current = false
      onChange({ date: value.format('YYYY-MM-DD') })
      return
    }
    pendingClear.current = true
  }

  const handleDateInvalid = (message: string | null) => {
    setDateError(message)
    if (!message && pendingClear.current && filters.date) onChange({ date: undefined })
    pendingClear.current = false
  }

  // Giữ cùng một đối tượng ngày giữa các lần render để DatePicker không ghi đè chữ gõ sai bằng ngày đang lọc
  const dateValue = useMemo(() => (filters.date ? dayjs(filters.date) : null), [filters.date])

  const hasFilter = Boolean(filters.status || filters.date)

  const handleReset = () => {
    pendingClear.current = false
    setDateError(null)
    setDateResetKey((key) => key + 1)
    onReset()
  }

  return (
    <FilterBar
      resultLabel={`${total} giao dịch`}
      actions={
        <Button variant='ghost' size='sm' icon='undo' onClick={handleReset} disabled={!hasFilter && !dateError}>
          Xóa lọc
        </Button>
      }
    >
      <Field label='Trạng thái' htmlFor='bank-transaction-filter-status' className='w-full sm:w-56'>
        <Select
          id='bank-transaction-filter-status'
          value={filters.status ?? ''}
          onChange={(event) =>
            onChange({ status: (event.target.value || undefined) as BankTransactionStatus | undefined })
          }
          placeholder='Tất cả trạng thái'
          options={STATUS_OPTIONS}
        />
      </Field>

      <Field label='Ngày giao dịch' htmlFor='bank-transaction-filter-date' error={dateError} className='w-full sm:w-56'>
        <DatePicker
          id='bank-transaction-filter-date'
          value={dateValue}
          onChange={handleDateChange}
          onInvalidChange={handleDateInvalid}
          resetKey={dateResetKey}
        />
      </Field>
    </FilterBar>
  )
}

export default BankTransactionToolbar
