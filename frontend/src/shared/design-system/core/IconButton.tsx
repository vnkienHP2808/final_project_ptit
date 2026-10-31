import { forwardRef, type ButtonHTMLAttributes, type MouseEvent } from 'react'
import { Icon } from './Icon'
import type { IconName } from './icon-map'
import { Spinner } from './Spinner'

export interface IconButtonProps extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'onClick'> {
  icon: IconName
  /** Required accessible label; also shown as tooltip */
  label: string
  variant?: 'ghost' | 'secondary' | 'primary' | 'danger-ghost' | 'ai'
  size?: 'sm' | 'md' | 'lg'
  loading?: boolean
  /** Show label as hover tooltip (default true) */
  tooltip?: boolean
  disabled?: boolean
  onClick?: (e: MouseEvent) => void
  className?: string
}

export const IconButton = forwardRef<HTMLButtonElement, IconButtonProps>(function IconButton(
  { icon, label, variant = 'ghost', size = 'md', loading = false, tooltip = true, disabled, className = '', ...rest },
  ref
) {
  const s = size === 'sm' ? 14 : size === 'lg' ? 18 : 16
  const btn = (
    <button
      ref={ref}
      type='button'
      aria-label={label}
      className={['sb-btn', 'sb-btn--icon', 'sb-btn--' + variant, size !== 'md' && 'sb-btn--' + size, className]
        .filter(Boolean)
        .join(' ')}
      disabled={disabled || loading}
      {...rest}
    >
      {loading ? <Spinner size={s - 2} /> : <Icon name={icon} size={s} />}
    </button>
  )
  if (!tooltip || !label) return btn
  return (
    <span className='sb-tooltip'>
      {btn}
      <span className='sb-tooltip__bubble' role='tooltip'>
        {label}
      </span>
    </span>
  )
})
