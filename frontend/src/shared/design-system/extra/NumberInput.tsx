import { forwardRef, useEffect, useRef, useState } from 'react'
import { Input, type InputProps } from '../forms/Input'
import { formatVnNumber, parseVnNumber } from './vn-format'

export interface NumberInputProps
  extends Omit<InputProps, 'value' | 'onChange' | 'defaultValue' | 'type' | 'min' | 'max'> {
  value: number | null
  /** Gọi với số hợp lệ, hoặc null khi ô trống / gõ sai / ngoài khoảng min–max */
  onChange: (value: number | null) => void
  /** Số chữ số thập phân tối đa (mặc định 0) */
  decimals?: number
  min?: number
  max?: number
}

/** Ô nhập số kiểu Việt Nam: gõ tự do, rời ô thì định dạng 1.250.000; gõ sai thì báo lỗi tại chỗ, không ném lỗi */
export const NumberInput = forwardRef<HTMLInputElement, NumberInputProps>(function NumberInput(
  { value, onChange, decimals = 0, min, max, error, onBlur, onFocus, ...rest },
  ref
) {
  const [text, setText] = useState(() => formatVnNumber(value, { decimals }))
  const [invalid, setInvalid] = useState(false)
  const lastEmitted = useRef<number | null>(value)

  // Giá trị đổi từ ngoài (reset form, nạp dữ liệu) thì hiển thị lại
  useEffect(() => {
    if (value !== lastEmitted.current) {
      lastEmitted.current = value
      setText(formatVnNumber(value, { decimals }))
      setInvalid(false)
    }
  }, [value, decimals])

  const read = (t: string) => {
    if (!t.trim()) return { n: null, bad: false }
    const n = parseVnNumber(t, { decimals })
    const bad = n === null || (min !== undefined && n < min) || (max !== undefined && n > max)
    return { n: bad ? null : n, bad }
  }

  const emit = (n: number | null) => {
    if (n === lastEmitted.current) return
    lastEmitted.current = n
    onChange(n)
  }

  return (
    <Input
      ref={ref}
      {...rest}
      numeric
      inputMode={decimals > 0 ? 'decimal' : 'numeric'}
      value={text}
      error={error || invalid}
      onFocus={onFocus}
      onChange={(e) => {
        const t = e.target.value
        setText(t)
        const { n } = read(t)
        // Đang gõ dở thì chưa đỏ ô, chỉ báo lỗi khi rời ô
        setInvalid(false)
        emit(n)
      }}
      onBlur={(e) => {
        const { n, bad } = read(text)
        setInvalid(bad)
        if (!bad) setText(formatVnNumber(n, { decimals }))
        emit(n)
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
