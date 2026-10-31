import type { CSSProperties, ReactNode } from 'react'
import { Icon } from '../core/Icon'
import type { IconName } from '../core/icon-map'

export interface CardProps {
  title?: ReactNode
  subtitle?: ReactNode
  icon?: IconName
  actions?: ReactNode
  footer?: ReactNode
  /** Remove body padding — for tables */
  flush?: boolean
  className?: string
  style?: CSSProperties
  children?: ReactNode
}

export function Card({
  title,
  subtitle,
  icon,
  actions,
  footer,
  flush = false,
  children,
  className = '',
  style
}: CardProps) {
  return (
    <section className={'sb-card ' + className} style={style}>
      {(title || actions) && (
        <div className='sb-card__head'>
          <div style={{ minWidth: 0, flex: '1 1 auto' }}>
            {title && (
              <h2 className='sb-card__title'>
                {icon && <Icon name={icon} size={15} style={{ color: 'var(--text-muted)' }} />}
                {title}
              </h2>
            )}
            {subtitle && <div className='sb-card__sub'>{subtitle}</div>}
          </div>
          {actions && <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>{actions}</div>}
        </div>
      )}
      <div className={'sb-card__body' + (flush ? ' sb-card__body--flush' : '')}>{children}</div>
      {footer && <div className='sb-card__foot'>{footer}</div>}
    </section>
  )
}
