import type { ReactNode } from 'react'
import { Icon } from '../core/Icon'
import { Spinner } from '../core/Spinner'
import type { IconName } from '../core/icon-map'
import { TONE_COLOR, TONE_ICON, type FeedbackTone } from './tone-icons'

export interface AlertProps {
  tone?: FeedbackTone
  title?: ReactNode
  children?: ReactNode
  actions?: ReactNode
  icon?: IconName
  onClose?: () => void
}

export function Alert({ tone = 'info', title, children, actions, icon, onClose }: AlertProps) {
  return (
    <div className={'sb-alert sb-tone-' + tone} role={tone === 'danger' ? 'alert' : 'status'}>
      <span className='sb-alert__icon' style={{ color: TONE_COLOR[tone] }}>
        {/* 'loading' là glyph tĩnh: dùng Spinner để biểu tượng quay thật */}
        {icon === 'loading' ? <Spinner size={14} /> : <Icon name={icon || TONE_ICON[tone]} />}
      </span>
      <div className='sb-alert__body'>
        {title && (
          <strong className='sb-alert__title' style={{ color: 'var(--text-strong)' }}>
            {title}
          </strong>
        )}
        {children && <div className='sb-alert__desc'>{children}</div>}
        {actions && <div className='sb-alert__actions'>{actions}</div>}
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
            height: 20,
            display: 'inline-flex'
          }}
        >
          <Icon name='close' size={12} />
        </button>
      )}
    </div>
  )
}
