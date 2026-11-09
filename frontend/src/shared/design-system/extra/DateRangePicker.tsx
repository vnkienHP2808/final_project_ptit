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

export type DateRange = [Dayjs | null, Dayjs | null]

export interface DateRangePickerProps {
  value: DateRange
  /** Ngày đầu luôn ≤ ngày cuối (nhập ngược sẽ tự đảo); ô trống hoặc sai → null ở vị trí đó */
  onChange: (value: DateRange) => void
  minDate?: Dayjs
  maxDate?: Dayjs
  disabled?: boolean
  error?: boolean
  /** Đổi giá trị này để hai ô hiển thị lại từ `value`, xóa chữ gõ sai (vd. khi bấm "Xóa lọc") */
  resetKey?: unknown
  /** Rời ô: câu lỗi khi một trong hai ô có chữ mà sai hoặc ngoài khoảng, null khi cả hai hợp lệ hoặc rỗng */
  onInvalidChange?: (message: string | null) => void
}

const sameRange = (a: DateRange, b: DateRange) =>
  a.every((d, i) => (d === null ? b[i] === null : b[i] !== null && d.isSame(b[i], 'day')))

const CALENDAR_LABELS = ['Chọn ngày bắt đầu', 'Chọn ngày kết thúc'] as const
export function DateRangePicker({
  value,
  onChange,
  minDate,
  maxDate,
  disabled,
  error,
  resetKey,
  onInvalidChange
}: DateRangePickerProps) {
  const [texts, setTexts] = useState<[string, string]>([formatVnDate(value[0]), formatVnDate(value[1])])
  const [invalid, setInvalid] = useState<[boolean, boolean]>([false, false])
  const [openField, setOpenField] = useState<0 | 1 | null>(null)
  const onInvalidChangeRef = useRef(onInvalidChange)
  onInvalidChangeRef.current = onInvalidChange
  const lastEmitted = useRef<DateRange>(value)

  useOnResetKey(resetKey, () => {
    lastEmitted.current = value
    setTexts([formatVnDate(value[0]), formatVnDate(value[1])])
    setInvalid([false, false])
    onInvalidChange?.(null)
  })

  useEffect(() => {
    if (!sameRange(value, lastEmitted.current)) {
      lastEmitted.current = value
      setTexts([formatVnDate(value[0]), formatVnDate(value[1])])
      setInvalid([false, false])
      // Giá trị đặt từ code (reset form, nút hôm nay…): bỏ lỗi đã báo để trang không khóa nút Lưu mãi
      onInvalidChangeRef.current?.(null)
    }
  }, [value])

  const emit = (range: DateRange) => {
    lastEmitted.current = range
    setTexts([formatVnDate(range[0]), formatVnDate(range[1])])
    onChange(range)
  }

  const commit = () => {
    const parsed = texts.map((t) => {
      if (!t.trim()) return { d: null, bad: false }
      const d = parseVnDate(t)
      const ok = d !== null && inRange(d, minDate, maxDate)
      return { d: ok ? d : null, bad: !ok, wrongFormat: d === null }
    })
    setInvalid([parsed[0].bad, parsed[1].bad])
    const firstBad = parsed.find((x) => x.bad)
    onInvalidChange?.(
      firstBad
        ? firstBad.wrongFormat
          ? 'Ngày không hợp lệ, nhập theo dạng DD/MM/YYYY'
          : 'Ngày nằm ngoài khoảng cho phép'
        : null
    )
    let [a, b] = [parsed[0].d, parsed[1].d]
    if (a && b && a.isAfter(b, 'day')) [a, b] = [b, a]
    // Giữ nguyên chữ người dùng gõ ở ô sai để họ sửa; ô hợp lệ thì chuẩn hóa
    lastEmitted.current = [a, b]
    setTexts([parsed[0].bad ? texts[0] : formatVnDate(a), parsed[1].bad ? texts[1] : formatVnDate(b)])
    onChange([a, b])
  }

  const field = (i: 0 | 1, label: string) => (
    <Input
      value={texts[i]}
      placeholder={VN_DATE_FORMAT}
      aria-label={label}
      disabled={disabled}
      error={error || invalid[i]}
      inputMode='numeric'
      style={{ flex: 1, minWidth: 0 }}
      onChange={(e) => setTexts((t) => (i === 0 ? [e.target.value, t[1]] : [t[0], e.target.value]))}
      onBlur={commit}
      onKeyDown={(e) => {
        if (e.key === 'Enter') commit()
      }}
      suffix={
        <Popover
          open={openField === i}
          onOpenChange={(o) => setOpenField(o ? i : null)}
          placement='bottom-start'
          className='sb-calendar'
          trigger={
            <IconButton icon='calendar' label={CALENDAR_LABELS[i]} size='sm' tooltip={false} disabled={disabled} />
          }
        >
          <DayPicker
            navLayout='around'
            mode='single'
            locale={vi}
            weekStartsOn={1}
            // Một tháng, đúng ô đang bấm — không phải lịch chọn khoảng hai tháng
            numberOfMonths={1}
            selected={value[i]?.toDate()}
            defaultMonth={(value[i] ?? value[i === 0 ? 1 : 0] ?? minDate)?.toDate()}
            disabled={disabledDays(minDate, maxDate)}
            onSelect={(day) => {
              // Bấm lại đúng ngày đang chọn: DayPicker bỏ chọn (undefined), ở đây giữ nguyên ngày và chỉ đóng lịch
              if (!day) {
                setOpenField(null)
                return
              }
              const picked = dayjs(day)
              const next: DateRange = i === 0 ? [picked, value[1]] : [value[0], picked]
              // Chọn ngược (Từ ngày > Đến ngày) thì đảo lại, giống khi gõ tay
              const [a, b] = next[0] && next[1] && next[0].isAfter(next[1], 'day') ? [next[1], next[0]] : next
              setInvalid([false, false])
              onInvalidChange?.(null)
              emit([a, b])
              setOpenField(null)
            }}
          />
        </Popover>
      }
    />
  )

  return (
    <div className='sb-daterange'>
      {field(0, 'Từ ngày')}
      <span className='sb-daterange__sep' aria-hidden='true'>
        –
      </span>
      {field(1, 'Đến ngày')}
    </div>
  )
}
