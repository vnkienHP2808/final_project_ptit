import { forwardRef, type ButtonHTMLAttributes, type MouseEvent, type ReactNode } from 'react'
import { Icon } from './Icon'
import type { IconName } from './icon-map'
import { Spinner } from './Spinner'

/** Action button. One primary per view region; verbs in Vietnamese ("Lưu", "Thêm sản phẩm"). */
export interface ButtonProps extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'type' | 'onClick'> {
  variant?: 'primary' | 'secondary' | 'ghost' | 'subtle' | 'danger' | 'danger-ghost' | 'ai' | 'link'
  size?: 'sm' | 'md' | 'lg'
  /** Leading icon name */
  icon?: IconName
  /** Trailing icon name (e.g. 'down' for menus, 'arrow-right') */
  iconRight?: IconName
  /** Shows a spinner and disables the button — use while submitting */
  loading?: boolean
  block?: boolean
  disabled?: boolean
  href?: string
  type?: 'button' | 'submit' | 'reset'
  onClick?: (e: MouseEvent) => void
  className?: string
  children?: ReactNode
}

// forwardRef để Popover/DropdownMenu dùng Button làm nút mở (cần ref để định vị)
export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  {
    variant = 'secondary',
    size = 'md',
    icon,
    iconRight,
    loading = false,
    block = false,
    disabled,
    children,
    className = '',
    type = 'button',
    href,
    onClick,
    ...rest
  },
  ref
) {
  const cls = ['sb-btn', 'sb-btn--' + variant, size !== 'md' && 'sb-btn--' + size, block && 'sb-btn--block', className]
    .filter(Boolean)
    .join(' ')
  const iconSize = size === 'sm' ? 13 : size === 'lg' ? 16 : 14
  const content = (
    <>
      {loading ? <Spinner size={iconSize} /> : icon ? <Icon name={icon} size={iconSize} /> : null}
      {children}
      {iconRight && !loading ? <Icon name={iconRight} size={iconSize - 2} /> : null}
    </>
  )
  if (href)
    return (
      <a href={href} className={cls} aria-disabled={disabled || undefined} onClick={onClick}>
        {content}
      </a>
    )
  return (
    <button
      ref={ref}
      type={type}
      className={cls}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      onClick={onClick}
      {...rest}
    >
      {content}
    </button>
  )
})
