import type { ReactNode } from 'react'
import { Icon } from '../core/Icon'
import { TONE_COLOR, TONE_ICON } from './tone-icons'

export interface ToastProps {
  tone?: 'success' | 'warning' | 'danger' | 'info'
  title: ReactNode
  description?: ReactNode
  action?: ReactNode
  onClose?: () => void
}

export function Toast({ tone = 'success', title, description, action, onClose }: ToastProps) {
  return (
    <div className='sb-toast' role={tone === 'danger' ? 'alert' : 'status'}>
      <span className='sb-toast__icon' style={{ color: TONE_COLOR[tone] }}>
        <Icon name={TONE_ICON[tone]} />
      </span>
      <div style={{ flex: 1, minWidth: 0 }}>
        <strong className='sb-toast__title'>{title}</strong>
        {description && <span className='sb-toast__desc'>{description}</span>}
        {action && <div style={{ marginTop: 8 }}>{action}</div>}
      </div>
      {onClose && (
        <button
          type='button'
          onClick={onClose}
          aria-label='Đóng'
          style={{
            border: 0,
            background: 'none',
            cursor: 'pointer',
            color: 'var(--text-muted)',
            padding: 2,
            display: 'inline-flex'
          }}
        >
          <Icon name='close' size={12} />
        </button>
      )}
    </div>
  )
}

export interface ToastStackProps {
  children?: ReactNode
  /** Static positioning for previews */
  inline?: boolean
}

export function ToastStack({ children, inline = false }: ToastStackProps) {
  return (
    <div className='sb-toasts' style={inline ? { position: 'static', width: 360 } : undefined}>
      {children}
    </div>
  )
}
