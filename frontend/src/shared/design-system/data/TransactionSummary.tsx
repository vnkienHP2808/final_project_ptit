import type { ReactNode } from 'react'
import { Money } from '../core/Money'

export interface SummaryLine {
  label: ReactNode
  value: number | ReactNode
  /** Indented smaller row, e.g. VAT breakdown */
  sub?: boolean
  tone?: 'positive' | 'negative'
}

export interface TransactionSummaryProps {
  lines: SummaryLine[]
  total?: { label: ReactNode; value: number | ReactNode }
  meta?: ReactNode
}

const val = (v: number | ReactNode) => (typeof v === 'number' ? <Money value={v} /> : v)

export function TransactionSummary({ lines = [], total, meta }: TransactionSummaryProps) {
  return (
    <div className='sb-txsum'>
      {lines.map((l, i) => (
        <div key={i} className={'sb-txsum__row' + (l.sub ? ' sb-txsum__row--sub' : '')}>
          <span>{l.label}</span>
          <strong
            style={{
              color:
                l.tone === 'negative'
                  ? 'var(--money-negative)'
                  : l.tone === 'positive'
                    ? 'var(--money-positive)'
                    : undefined
            }}
          >
            {val(l.value)}
          </strong>
        </div>
      ))}
      {total && (
        <div className='sb-txsum__total'>
          <span>{total.label}</span>
          <strong>{val(total.value)}</strong>
        </div>
      )}
      {meta && <div className='sb-txsum__meta'>{meta}</div>}
    </div>
  )
}
