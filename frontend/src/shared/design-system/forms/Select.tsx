import { forwardRef, type SelectHTMLAttributes } from 'react'
import { Icon } from '../core/Icon'
import type { IconName } from '../core/icon-map'

export interface SelectOption {
  value: string | number
  label: string
}

export interface SelectProps extends Omit<SelectHTMLAttributes<HTMLSelectElement>, 'size'> {
  options: Array<SelectOption | string>
  /** Empty first option, e.g. 'Tất cả nhóm' */
  placeholder?: string
  size?: 'sm' | 'md' | 'lg'
  error?: boolean
  icon?: IconName
}

export const Select = forwardRef<HTMLSelectElement, SelectProps>(function Select(
  { options = [], placeholder, size = 'md', error, disabled, icon, className = '', style, ...rest },
  ref
) {
  const cls = [
    'sb-input',
    'sb-select',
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
      <select
        ref={ref}
        className='sb-input__control'
        disabled={disabled}
        aria-invalid={error ? true : undefined}
        {...rest}
      >
        {placeholder !== undefined && <option value=''>{placeholder}</option>}
        {options.map((o) =>
          typeof o === 'string' ? (
            <option key={o} value={o}>
              {o}
            </option>
          ) : (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          )
        )}
      </select>
      <Icon name='down' size={11} className='sb-select__chev' />
    </div>
  )
})
