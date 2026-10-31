import dayjs, { type Dayjs } from 'dayjs'
import { useEffect, useRef, useState } from 'react'
import { IconButton } from '../core/IconButton'
import { Input } from '../forms/Input'
import { useOnResetKey } from '../internal/useOnResetKey'
import { Popover } from './Popover'
import { formatVnMonth, parseVnMonth, VN_MONTH_FORMAT } from './vn-format'

export interface MonthPickerProps {
  /** Ngày đầu tháng, hoặc null */
  value: Dayjs | null
  /** Gọi với ngày đầu tháng hợp lệ, hoặc null khi ô trống / gõ sai / ngoài khoảng */
  onChange: (value: Dayjs | null) => void
  minMonth?: Dayjs
  maxMonth?: Dayjs
  placeholder?: string
  disabled?: boolean
  error?: boolean
  /** Đổi giá trị này để ô hiển thị lại từ `value`, xóa chữ gõ sai (vd. khi bấm "Xóa lọc") */
  resetKey?: unknown
  'aria-label'?: string
  id?: string
  /** Rời ô: câu lỗi khi chữ không rỗng mà sai hoặc ngoài khoảng, null khi hợp lệ hoặc rỗng */
  onInvalidChange?: (message: string | null) => void
}

const inRange = (m: Dayjs, min?: Dayjs, max?: Dayjs) =>
  !(min && m.isBefore(min, 'month')) && !(max && m.isAfter(max, 'month'))

/** Chọn tháng: gõ MM/YYYY hoặc chọn trên lưới 12 tháng; giá trị luôn là ngày đầu tháng */
export function MonthPicker({
  value,
  onChange,
  minMonth,
  maxMonth,
  placeholder = VN_MONTH_FORMAT,
  disabled,
  error,
  resetKey,
  'aria-label': ariaLabel,
  id,
  onInvalidChange
}: MonthPickerProps) {
  const [text, setText] = useState(formatVnMonth(value))
  const [invalid, setInvalid] = useState(false)
  const [open, setOpen] = useState(false)
  const [year, setYear] = useState(() => (value ?? dayjs()).year())
  const onInvalidChangeRef = useRef(onInvalidChange)
  onInvalidChangeRef.current = onInvalidChange
  const lastEmitted = useRef<Dayjs | null>(value)

  useEffect(() => {
    const same =
      value === lastEmitted.current || (value && lastEmitted.current && value.isSame(lastEmitted.current, 'month'))
    if (!same) {
      lastEmitted.current = value
      setText(formatVnMonth(value))
      setInvalid(false)
      // Giá trị đặt từ code (reset form, nút hôm nay…): bỏ lỗi đã báo để trang không khóa nút Lưu mãi
      onInvalidChangeRef.current?.(null)
    }
  }, [value])

  useOnResetKey(resetKey, () => {
    lastEmitted.current = value
    setText(formatVnMonth(value))
    setInvalid(false)
    onInvalidChange?.(null)
  })

  const emit = (m: Dayjs | null) => {
    lastEmitted.current = m
    onChange(m)
  }

  const commit = () => {
    if (!text.trim()) {
      setInvalid(false)
      emit(null)
      onInvalidChange?.(null)
      return
    }
    const m = parseVnMonth(text)
    const ok = m !== null && inRange(m, minMonth, maxMonth)
    setInvalid(!ok)
    emit(ok ? m : null)
    onInvalidChange?.(
      ok ? null : m === null ? 'Tháng không hợp lệ, nhập theo dạng MM/YYYY' : 'Tháng nằm ngoài khoảng cho phép'
    )
  }

  const pick = (month: number) => {
    const m = dayjs(new Date(year, month, 1))
    setText(formatVnMonth(m))
    setInvalid(false)
    emit(m)
    onInvalidChange?.(null)
    setOpen(false)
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
          onOpenChange={(o) => {
            setOpen(o)
            if (o) setYear((value ?? dayjs()).year())
          }}
          placement='bottom-end'
          className='sb-monthgrid'
          trigger={<IconButton icon='calendar' label='Chọn tháng' size='sm' tooltip={false} disabled={disabled} />}
        >
          <div className='sb-monthgrid__head'>
            <IconButton icon='left' label='Năm trước' size='sm' tooltip={false} onClick={() => setYear((y) => y - 1)} />
            <span className='sb-monthgrid__year sb-num'>{year}</span>
            <IconButton icon='right' label='Năm sau' size='sm' tooltip={false} onClick={() => setYear((y) => y + 1)} />
          </div>
          <div className='sb-monthgrid__grid'>
            {Array.from({ length: 12 }, (_, i) => {
              const m = dayjs(new Date(year, i, 1))
              const selected = value !== null && value.isSame(m, 'month')
              return (
                <button
                  key={i}
                  type='button'
                  className='sb-monthgrid__cell'
                  aria-label={`Tháng ${i + 1}/${year}`}
                  aria-pressed={selected}
                  disabled={!inRange(m, minMonth, maxMonth)}
                  onClick={() => pick(i)}
                >
                  Th {i + 1}
                </button>
              )
            })}
          </div>
        </Popover>
      }
    />
  )
}
