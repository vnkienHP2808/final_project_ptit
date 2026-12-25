import { useState, type FormEvent } from 'react'
import dayjs from 'dayjs'
import { Button, DatePicker, Field, FilterBar } from '@/shared/design-system'
import SupplierSelect from '../supplier-select'

interface PurchaseOrderToolbarProps {
  supplierId?: number
  date?: string
  total: number
  onSupplierChange: (value?: number) => void
  onDateChange: (value?: string) => void
  onReset: () => void
}

const PurchaseOrderToolbar = ({
  supplierId,
  date,
  total,
  onSupplierChange,
  onDateChange,
  onReset
}: PurchaseOrderToolbarProps) => {
  // Tăng khi "Xóa lọc" để ô ngày bỏ cả chữ gõ sai (giá trị vẫn là undefined nên ô không tự biết mà xóa)
  const [dateResetKey, setDateResetKey] = useState(0)
  const [hasDateText, setHasDateText] = useState(false)
  const [dateError, setDateError] = useState<string | null>(null)
  const hasFilter = Boolean(supplierId || date)

  // Theo dõi chữ trong ô ngày để bật "Xóa lọc" cả khi người dùng mới gõ dở hoặc gõ sai
  const handleDateInput = (event: FormEvent<HTMLDivElement>) => {
    const input = event.currentTarget.querySelector('input')
    setHasDateText(Boolean(input?.value.trim()))
  }

  const handleReset = () => {
    setDateResetKey((key) => key + 1)
    setHasDateText(false)
    setDateError(null)
    onReset()
  }

  return (
    <FilterBar
      resultLabel={`Tổng cộng ${total} phiếu nhập`}
      actions={
        <Button variant='ghost' size='sm' icon='undo' onClick={handleReset} disabled={!hasFilter && !hasDateText}>
          Xóa lọc
        </Button>
      }
    >
      <Field label='Nhà cung cấp' className='w-full sm:w-72'>
        <SupplierSelect
          aria-label='Lọc theo nhà cung cấp'
          value={supplierId}
          onChange={onSupplierChange}
          placeholder='Lọc theo nhà cung cấp'
        />
      </Field>

      <Field label='Ngày nhập' className='w-full sm:w-48' error={dateError ?? undefined}>
        <div onInput={handleDateInput}>
          <DatePicker
            aria-label='Lọc theo ngày nhập'
            value={date ? dayjs(date) : null}
            // Gõ sai ngày: giữ nguyên lọc ngày đang có và báo lỗi, không lặng lẽ bỏ lọc (danh sách sẽ hiện mọi phiếu)
            onChange={(value) => {
              if (!value && hasDateText) return
              onDateChange(value ? value.format('YYYY-MM-DD') : undefined)
            }}
            onInvalidChange={setDateError}
            resetKey={dateResetKey}
          />
        </div>
      </Field>
    </FilterBar>
  )
}

export default PurchaseOrderToolbar
