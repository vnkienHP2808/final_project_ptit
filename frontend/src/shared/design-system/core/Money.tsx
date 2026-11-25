import type { CSSProperties } from 'react'
import { formatMoney } from './format'

/** VND amount, Vietnamese grouping: 1.250.000 đ */
export interface MoneyProps {
  value: number | null | undefined
  /** Currency suffix; default 'đ'. Pass null to omit (e.g. inside a column titled "Thành tiền (đ)") */
  unit?: string | null
  /** Prefix + on positive values (deltas, debts paid) */
  signed?: boolean
  /** 1,2 tr / 3,45 tỷ — dashboards only, never on invoices */
  compact?: boolean
  /** 'auto' colours by sign; positive/negative force a colour */
  tone?: 'none' | 'auto' | 'positive' | 'negative'
  strong?: boolean
  className?: string
  style?: CSSProperties
}

function toneClass(tone: MoneyProps['tone'], n: number) {
  if (tone === 'auto') return n > 0 ? 'sb-money--positive' : n < 0 ? 'sb-money--negative' : ''
  if (tone === 'positive') return 'sb-money--positive'
  if (tone === 'negative') return 'sb-money--negative'
  return ''
}

export function Money({
  value,
  unit = 'đ',
  signed = false,
  compact = false,
  tone = 'none',
  strong = false,
  className = '',
  style
}: MoneyProps) {
  const text = formatMoney(value, { unit: null, signed, compact })
  return (
    <span
      className={['sb-money', toneClass(tone, Number(value)), className].filter(Boolean).join(' ')}
      style={{ fontWeight: strong ? 600 : undefined, ...style }}
      title={formatMoney(value, { unit, signed })}
    >
      {text}
      {unit && text !== '—' ? <span className='sb-money__unit'>{unit}</span> : null}
    </span>
  )
}
