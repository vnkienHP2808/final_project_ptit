import { forwardRef, type CSSProperties, type InputHTMLAttributes, type ReactNode } from 'react'
import { Icon } from '../core/Icon'
import type { IconName } from '../core/icon-map'

export interface InputProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'size' | 'prefix'> {
  size?: 'sm' | 'md' | 'lg'
  /** Leading icon, e.g. 'search', 'barcode' */
  icon?: IconName
  /** Text affix before the value */
  prefix?: ReactNode
  /** Text affix after the value, e.g. 'đ', '%', 'kg' */
  suffix?: ReactNode
  error?: boolean
  /** Right-aligned tabular figures for quantities and money */
  numeric?: boolean
  clearable?: boolean
  onClear?: () => void
  inputStyle?: CSSProperties
}

// forwardRef để react-hook-form `register` gắn được ref vào <input> thật
export const Input = forwardRef<HTMLInputElement, InputProps>(function Input(
  {
    size = 'md',
    icon,
    prefix,
    suffix,
    error,
    disabled,
    numeric,
    className = '',
    style,
    inputStyle,
    clearable,
    onClear,
    ...rest
  },
  ref
) {
  const cls = [
    'sb-input',
    size !== 'md' && 'sb-input--' + size,
    error && 'sb-input--error',
    disabled && 'sb-input--disabled',
    className
  ]
    .filter(Boolean)
    .join(' ')
  return (
    <div className={cls} style={style}>
      {icon && <Icon name={icon} size={14} style={{ color: 'var(--slate-400)' }} />}
      {prefix && <span className='sb-input__affix'>{prefix}</span>}
      <input
        ref={ref}
        className={'sb-input__control' + (numeric ? ' sb-input__control--num' : '')}
        disabled={disabled}
        aria-invalid={error ? true : undefined}
        inputMode={numeric ? 'numeric' : undefined}
        style={inputStyle}
        {...rest}
      />
      {clearable && rest.value ? (
        <button
          type='button'
          onClick={onClear}
          aria-label='Xóa'
          style={{
            border: 0,
            background: 'none',
            padding: 0,
            cursor: 'pointer',
            color: 'var(--slate-400)',
            display: 'inline-flex'
          }}
        >
          <Icon name='close-circle' size={13} />
        </button>
      ) : null}
      {suffix && <span className='sb-input__affix'>{suffix}</span>}
    </div>
  )
})
