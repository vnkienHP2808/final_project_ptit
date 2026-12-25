import type { ReactNode } from 'react'
import { Badge } from '../core/Badge'
import { Icon } from '../core/Icon'
import { Money } from '../core/Money'

export interface CalcRow {
  /** '+', '−', '×', '=' */
  op?: string
  label: ReactNode
  note?: ReactNode
  value: number | ReactNode
}

/** Step-by-step figure (e.g. corporate income tax estimate) shown inside an assistant answer. */
export interface CalculationCardProps {
  title?: ReactNode
  /** Badge — "Ước tính", "Theo dữ liệu kỳ 3/2026" */
  basis?: ReactNode
  rows: CalcRow[]
  result?: { label: ReactNode; value: number | ReactNode }
  /** Assumptions behind the figure */
  note?: ReactNode
}

const show = (x: number | ReactNode) => (typeof x === 'number' ? <Money value={x} /> : x)

export function CalculationCard({
  title = 'Cách tính',
  basis = 'Ước tính',
  rows = [],
  result,
  note
}: CalculationCardProps) {
  return (
    <div className='sb-calc'>
      <div className='sb-calc__head'>
        <Icon name='calculator' size={13} />
        {title}
        {basis && (
          <Badge tone='neutral' size='sm' dot={false}>
            {basis}
          </Badge>
        )}
      </div>
      <div className='sb-calc__rows'>
        {rows.map((r, i) => (
          <div key={i} className='sb-calc__row'>
            <span className='sb-calc__op'>{r.op || ''}</span>
            <span className='sb-calc__label'>
              {r.label}
              {r.note && <small>{r.note}</small>}
            </span>
            <span className='sb-calc__val'>{show(r.value)}</span>
          </div>
        ))}
      </div>
      {result && (
        <div className='sb-calc__result'>
          <span>{result.label}</span>
          <strong>{show(result.value)}</strong>
        </div>
      )}
      {note && <div className='sb-calc__note'>{note}</div>}
    </div>
  )
}
