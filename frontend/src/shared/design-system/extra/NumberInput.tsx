import { forwardRef, useEffect, useRef, useState } from 'react'
import { Input, type InputProps } from '../forms/Input'
import { useOnResetKey } from '../internal/useOnResetKey'
import { formatVnNumber, parseVnNumber } from './vn-format'

export interface NumberInputProps
  extends Omit<InputProps, 'value' | 'onChange' | 'defaultValue' | 'type' | 'min' | 'max'> {
  value: number | null
  /** Gọi với số hợp lệ, hoặc null khi ô trống / gõ sai / ngoài khoảng min–max */
  onChange: (value: number | null) => void
  /**
   * Báo chữ trong ô có hợp lệ không, để trang phân biệt "ô trống" với "gõ sai" (cả hai đều cho onChange(null)).
   * Gọi khi rời ô hoặc nhấn Enter: câu lỗi nếu chữ không rỗng mà sai, null nếu hợp lệ hoặc trống.
   * Cũng gọi null khi giá trị ngoài đổi, khi `resetKey` đổi, hoặc khi đang gõ mà chữ hợp lệ trở lại.
   */
  onInvalidChange?: (message: string | null) => void
  /** Số chữ số thập phân tối đa (mặc định 0) */
  decimals?: number
  min?: number
  max?: number
  /** Đổi giá trị này (vd. tăng số khi bấm "Xóa lọc") để ô hiển thị lại từ `value`, xóa chữ gõ sai */
  resetKey?: unknown
}

const DECIMAL_COMMA_HINT = 'Dùng dấu phẩy cho phần thập phân'
const INVALID_MESSAGE = 'Giá trị không hợp lệ'

// "1.500" trong ô có phần thập phân: có thể là 1500 (nhóm nghìn) hoặc 1,5 (gõ dấu chấm thập phân) → không đoán
const AMBIGUOUS_DOT = /^-?\d{1,3}\.\d{3}$/
// Đúng một dấu chấm: "7.5", "12.25"; là dấu thập phân nếu số chữ số sau dấu chấm không vượt `decimals`
const SINGLE_DOT = /^(-?)(\d+)\.(\d+)$/

interface ReadResult {
  n: number | null
  /** Câu lỗi khi chữ không rỗng mà sai; null khi hợp lệ hoặc trống */
  error: string | null
}

/** Ô nhập số kiểu Việt Nam: gõ tự do, rời ô thì định dạng 1.250.000; gõ sai thì báo lỗi tại chỗ, không ném lỗi */
export const NumberInput = forwardRef<HTMLInputElement, NumberInputProps>(function NumberInput(
  {
    value,
    onChange,
    onInvalidChange,
    decimals = 0,
    min,
    max,
    error,
    onBlur,
    onFocus,
    onKeyDown,
    resetKey,
    title,
    ...rest
  },
  ref
) {
  const [text, setText] = useState(() => formatVnNumber(value, { decimals }))
  const [invalid, setInvalid] = useState(false)
  // Câu lỗi hiện ở title của ô (vd. "Dùng dấu phẩy cho phần thập phân")
  const [hint, setHint] = useState<string | undefined>()
  const lastEmitted = useRef<number | null>(value)
  const lastReported = useRef<string | null>(null)
  const invalidChangeRef = useRef(onInvalidChange)
  invalidChangeRef.current = onInvalidChange

  const report = (message: string | null) => {
    lastReported.current = message
    invalidChangeRef.current?.(message)
  }

  const showValue = () => {
    lastEmitted.current = value
    setText(formatVnNumber(value, { decimals }))
    setInvalid(false)
    setHint(undefined)
    report(null)
  }

  useOnResetKey(resetKey, showValue)

  // Giá trị đổi từ ngoài (reset form, nạp dữ liệu) thì hiển thị lại
  useEffect(() => {
    if (value !== lastEmitted.current) showValue()
    // showValue chỉ đọc value/decimals của lần render này
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value, decimals])

  const fmt = (n: number) => formatVnNumber(n, { decimals })

  const read = (t: string): ReadResult => {
    const s = t.trim().replace(/−/g, '-')
    if (!s) return { n: null, error: null }
    // Chữ đang hiện chính là giá trị đã định dạng (vd. 1.500 từ value 1500) thì không coi là mơ hồ
    if (t === formatVnNumber(lastEmitted.current, { decimals })) return { n: lastEmitted.current, error: null }
    let n: number | null = null
    if (decimals > 0) {
      const dot = SINGLE_DOT.exec(s)
      if (dot && dot[3].length <= decimals) {
        const abs = Number(`${dot[2]}.${dot[3]}`)
        n = dot[1] ? -abs : abs
      } else if (AMBIGUOUS_DOT.test(s)) {
        return { n: null, error: DECIMAL_COMMA_HINT }
      }
    }
    if (n === null) n = parseVnNumber(t, { decimals })
    if (n === null) return { n: null, error: decimals > 0 && s.includes('.') ? DECIMAL_COMMA_HINT : INVALID_MESSAGE }
    if (min !== undefined && n < min) return { n: null, error: `Giá trị tối thiểu là ${fmt(min)}` }
    if (max !== undefined && n > max) return { n: null, error: `Giá trị tối đa là ${fmt(max)}` }
    return { n, error: null }
  }

  const emit = (n: number | null) => {
    if (n === lastEmitted.current) return
    lastEmitted.current = n
    onChange(n)
  }

  // Rời ô hoặc Enter: đỏ ô và báo lỗi nếu sai, định dạng lại nếu hợp lệ
  const commit = () => {
    const { n, error: message } = read(text)
    setInvalid(message !== null)
    setHint(message ?? undefined)
    // Trang đã sửa lại số vừa gõ (vd. hạ chiết khấu về trần) mà giá trị không đổi thì effect đồng bộ không chạy:
    // khi rời ô, hiện đúng giá trị trang đang dùng để thứ người dùng thấy khớp với số tiền đang tính
    if (message === null && n !== null && value !== null && value !== n) {
      lastEmitted.current = value
      setText(formatVnNumber(value, { decimals }))
      report(null)
      return
    }
    if (message === null) setText(formatVnNumber(n, { decimals }))
    emit(n)
    report(message)
  }

  return (
    <Input
      ref={ref}
      {...rest}
      numeric
      inputMode={decimals > 0 ? 'decimal' : 'numeric'}
      value={text}
      title={hint ?? title}
      error={error || invalid}
      onFocus={onFocus}
      onChange={(e) => {
        const t = e.target.value
        setText(t)
        const { n, error: message } = read(t)
        // Đang gõ dở thì chưa đỏ ô, chỉ báo lỗi khi rời ô; chữ hợp lệ trở lại thì gỡ lỗi đã báo ngay
        setInvalid(false)
        emit(n)
        if (message === null && lastReported.current !== null) report(null)
      }}
      onKeyDown={(e) => {
        // Enter có thể gửi form mà không rời ô: báo lỗi trước để form kịp chặn
        if (e.key === 'Enter') commit()
        onKeyDown?.(e)
      }}
      onBlur={(e) => {
        commit()
        onBlur?.(e)
      }}
    />
  )
})

export type MoneyInputProps = Omit<NumberInputProps, 'decimals'>

/** Ô nhập tiền VND: số nguyên, không âm, hậu tố "đ" */
export const MoneyInput = forwardRef<HTMLInputElement, MoneyInputProps>(function MoneyInput(
  { suffix = 'đ', min = 0, ...rest },
  ref
) {
  return <NumberInput ref={ref} {...rest} decimals={0} min={min} suffix={suffix} />
})
