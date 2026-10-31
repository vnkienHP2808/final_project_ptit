import type { HTMLAttributes, ReactNode } from 'react'
import { Icon } from './Icon'
import type { IconName } from './icon-map'

export type Tone = 'success' | 'warning' | 'danger' | 'info' | 'neutral' | 'attention' | 'ai'

/** Pill status indicator — the state of a record (paid, pending, rejected…). */
export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  tone?: Tone
  /** Leading dot (default true); ignored when icon is set */
  dot?: boolean
  icon?: IconName
  size?: 'sm' | 'md'
  className?: string
  children?: ReactNode
}

export function Badge({
  tone = 'neutral',
  dot = true,
  icon,
  size = 'md',
  children,
  className = '',
  ...rest
}: BadgeProps) {
  return (
    <span
      className={['sb-badge', 'sb-tone-' + tone, size === 'sm' && 'sb-badge--sm', className].filter(Boolean).join(' ')}
      {...rest}
    >
      {icon ? <Icon name={icon} size={size === 'sm' ? 10 : 12} /> : dot ? <span className='sb-badge__dot' /> : null}
      <span>{children}</span>
    </span>
  )
}
