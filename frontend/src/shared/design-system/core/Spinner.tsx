import type { CSSProperties } from 'react'

export interface SpinnerProps {
  size?: number
  label?: string
  style?: CSSProperties
}

export function Spinner({ size = 14, label = 'Đang tải', style }: SpinnerProps) {
  return (
    <span
      className='sb-spinner'
      role='status'
      aria-label={label}
      style={{ width: size, height: size, borderWidth: size > 20 ? 3 : 2, ...style }}
    />
  )
}
