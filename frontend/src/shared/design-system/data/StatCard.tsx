import type { ReactNode } from 'react'
import { Icon } from '../core/Icon'
import type { IconName } from '../core/icon-map'

export interface StatCardProps {
  label: ReactNode
  /** Pre-formatted figure, e.g. formatMoney(v, { unit: null }) */
  value: ReactNode
  unit?: string
  icon?: IconName
  /** Percent number (sign drives colour) or a custom node */
  delta?: number | ReactNode
  deltaLabel?: ReactNode
  /** Override colour direction — e.g. costs going up = 'down' */
  trend?: 'up' | 'down' | 'flat'
  footer?: ReactNode
  onClick?: () => void
}

export function StatCard({ label, value, unit, icon, delta, deltaLabel, trend, footer, onClick }: StatCardProps) {
  const dir = trend || (typeof delta === 'number' ? (delta > 0 ? 'up' : delta < 0 ? 'down' : 'flat') : 'flat')
  const deltaText =
    typeof delta === 'number'
      ? (delta > 0 ? '+' : delta < 0 ? '−' : '') +
        Math.abs(delta).toLocaleString('vi-VN', { maximumFractionDigits: 1 }) +
        '%'
      : delta
  return (
    <div className='sb-stat' onClick={onClick} style={{ cursor: onClick ? 'pointer' : undefined }}>
      <span className='sb-stat__label'>
        {icon && <Icon name={icon} size={13} />}
        {label}
      </span>
      <span className='sb-stat__value'>
        {value}
        {unit && <span className='sb-stat__unit'>{unit}</span>}
      </span>
      {(delta !== undefined || deltaLabel) && (
        <span
          className={
            'sb-stat__delta' + (dir === 'up' ? ' sb-stat__delta--up' : dir === 'down' ? ' sb-stat__delta--down' : '')
          }
        >
          {dir !== 'flat' && <Icon name={dir === 'up' ? 'rise' : 'fall'} size={12} />}
          {deltaText}
          {deltaLabel && <span style={{ color: 'var(--text-muted)', fontWeight: 400 }}>{deltaLabel}</span>}
        </span>
      )}
      {footer}
    </div>
  )
}
