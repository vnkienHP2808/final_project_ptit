import type { ReactNode } from 'react'

export interface ProgressProps {
  /** 0–100; giá trị ngoài khoảng được kẹp lại */
  value: number
  tone?: 'primary' | 'success' | 'warning' | 'danger'
  label?: ReactNode
}

const TONE_COLOR = {
  primary: 'var(--action-primary)',
  success: 'var(--status-success-solid)',
  warning: 'var(--status-warning-solid)',
  danger: 'var(--status-danger-solid)'
}

export function Progress({ value, tone = 'primary', label }: ProgressProps) {
  const v = Math.min(100, Math.max(0, Number.isFinite(value) ? value : 0))
  return (
    <div className='sb-progress'>
      {label && (
        <div className='sb-progress__label'>
          <span>{label}</span>
          <span className='sb-num'>{Math.round(v)}%</span>
        </div>
      )}
      <div
        className='sb-progress__track'
        role='progressbar'
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(v)}
        aria-label={typeof label === 'string' ? label : undefined}
      >
        <div className='sb-progress__bar' style={{ width: v + '%', background: TONE_COLOR[tone] }} />
      </div>
    </div>
  )
}
