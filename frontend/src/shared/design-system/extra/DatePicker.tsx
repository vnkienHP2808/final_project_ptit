import dayjs, { type Dayjs } from 'dayjs'
import { useEffect, useRef, useState } from 'react'
import { DayPicker } from 'react-day-picker'
import { vi } from 'react-day-picker/locale'
import { IconButton } from '../core/IconButton'
import { Input } from '../forms/Input'
import { useOnResetKey } from '../internal/useOnResetKey'
import { disabledDays, inRange } from './date-range'
import { Popover } from './Popover'
import { formatVnDate, parseVnDate, VN_DATE_FORMAT } from './vn-format'

export interface DatePickerProps {
  value: Dayjs | null
  /** Gọi với ngày hợp lệ, hoặc null khi ô trống / gõ sai / ngoài khoảng minDate–maxDate */
  onChange: (value: Dayjs | null) => void
  minDate?: Dayjs
  maxDate?: Dayjs
  placeholder?: string
  disabled?: boolean
  error?: boolean
  'aria-label'?: string
  id?: string
  /** Đổi giá trị này để ô hiển thị lại từ `value`, xóa chữ gõ sai (vd. khi bấm "Xóa lọc") */
  resetKey?: unknown
  /** Rời ô: câu lỗi khi chữ không rỗng mà sai hoặc ngoài khoảng, null khi hợp lệ hoặc rỗng (để trang chặn lưu) */
  onInvalidChange?: (message: string | null) => void
}

export function DatePicker({
  value,
  onChange,
  minDate,
  maxDate,
  placeholder = VN_DATE_FORMAT,
  disabled,
  error,
  'aria-label': ariaLabel,
  id,
  resetKey,
  onInvalidChange
}: DatePickerProps) {
  const [text, setText] = useState(formatVnDate(value))
  const [invalid, setInvalid] = useState(false)
  const [open, setOpen] = useState(false)
  const onInvalidChangeRef = useRef(onInvalidChange)
  onInvalidChangeRef.current = onInvalidChange
  const lastEmitted = useRef<Dayjs | null>(value)

  useOnResetKey(resetKey, () => {
    lastEmitted.current = value
    setText(formatVnDate(value))
    setInvalid(false)
    onInvalidChange?.(null)
  })

  useEffect(() => {
    const same =
      value === lastEmitted.current || (value && lastEmitted.current && value.isSame(lastEmitted.current, 'day'))
    if (!same) {
      lastEmitted.current = value
      setText(formatVnDate(value))
      setInvalid(false)
      // Giá trị đặt từ code (reset form, nút hôm nay…): bỏ lỗi đã báo để trang không khóa nút Lưu mãi
      onInvalidChangeRef.current?.(null)
    }
  }, [value])

  const emit = (d: Dayjs | null) => {
    lastEmitted.current = d
    onChange(d)
  }

  const commit = () => {
    if (!text.trim()) {
      setInvalid(false)
      emit(null)
      onInvalidChange?.(null)
      return
    }
    const d = parseVnDate(text)
    const ok = d !== null && inRange(d, minDate, maxDate)
    setInvalid(!ok)
    emit(ok ? d : null)
    onInvalidChange?.(
      ok ? null : d === null ? 'Ngày không hợp lệ, nhập theo dạng DD/MM/YYYY' : 'Ngày nằm ngoài khoảng cho phép'
    )
  }

  return (
    <Input
      id={id}
      value={text}
      placeholder={placeholder}
      disabled={disabled}
      error={error || invalid}
      aria-label={ariaLabel}
      inputMode='numeric'
      onChange={(e) => setText(e.target.value)}
      onBlur={commit}
      onKeyDown={(e) => {
        if (e.key === 'Enter') commit()
      }}
      suffix={
        <Popover
          open={open}
          onOpenChange={setOpen}
          placement='bottom-end'
          className='sb-calendar'
          trigger={<IconButton icon='calendar' label='Chọn ngày' size='sm' tooltip={false} disabled={disabled} />}
        >
          <DayPicker
            navLayout='around'
            mode='single'
            locale={vi}
            weekStartsOn={1}
            selected={value?.toDate()}
            defaultMonth={value?.toDate() ?? minDate?.toDate()}
            disabled={disabledDays(minDate, maxDate)}
            onSelect={(date) => {
              // Bấm lại đúng ngày đang chọn: DayPicker bỏ chọn (undefined), ở đây giữ nguyên ngày và chỉ đóng lịch
              if (!date) {
                setOpen(false)
                return
              }
              const d = dayjs(date)
              setText(formatVnDate(d))
              setInvalid(false)
              emit(d)
              onInvalidChange?.(null)
              setOpen(false)
            }}
          />
        </Popover>
      }
    />
  )
}
