import type { ChangeEvent, InputHTMLAttributes, ReactNode } from 'react'
import { Icon } from '../core/Icon'

export interface CheckboxProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'type' | 'onChange'> {
  label?: ReactNode
  description?: ReactNode
  checked?: boolean
  /** Partial selection (table header) */
  indeterminate?: boolean
  disabled?: boolean
  onChange?: (e: ChangeEvent<HTMLInputElement>) => void
  name?: string
}

export function Checkbox({ label, description, checked, indeterminate, disabled, onChange, ...rest }: CheckboxProps) {
  return (
    <label className={'sb-check' + (disabled ? ' sb-check--disabled' : '')}>
      <input type='checkbox' checked={!!checked} disabled={disabled} onChange={onChange} {...rest} />
      <span className='sb-check__box'>
        {indeterminate ? (
          <span style={{ width: 8, height: 2, background: '#fff', borderRadius: 1 }} />
        ) : checked ? (
          <Icon name='check' size={11} />
        ) : null}
      </span>
      {(label || description) && (
        <span>
          {label}
          {description && <span className='sb-check__desc'>{description}</span>}
        </span>
      )}
    </label>
  )
}
