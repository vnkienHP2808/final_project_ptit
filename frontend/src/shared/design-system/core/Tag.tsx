import type { HTMLAttributes, ReactNode } from 'react'
import type { Tone } from './Badge'
import { Icon } from './Icon'
import type { IconName } from './icon-map'

/** Square-cornered label for attributes (category, VAT rate, unit, role) or removable filter chips. */
export interface TagProps extends HTMLAttributes<HTMLSpanElement> {
  tone?: Tone
  icon?: IconName
  /** Renders a close button — use for active filter chips */
  onRemove?: () => void
  className?: string
  children?: ReactNode
}

export function Tag({ tone, icon, onRemove, children, className = '', ...rest }: TagProps) {
  return (
    <span className={['sb-tag', tone && 'sb-tone-' + tone, className].filter(Boolean).join(' ')} {...rest}>
      {icon && <Icon name={icon} size={11} />}
      <span>{children}</span>
      {onRemove && (
        <button type='button' className='sb-tag__close' aria-label='Bỏ' onClick={onRemove}>
          <Icon name='close' size={9} />
        </button>
      )}
    </span>
  )
}
