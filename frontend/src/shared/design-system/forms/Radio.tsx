import type { ChangeEvent, ReactNode } from 'react'

export interface RadioProps {
  label?: ReactNode
  description?: ReactNode
  checked?: boolean
  disabled?: boolean
  name?: string
  value?: string
  onChange?: (e: ChangeEvent<HTMLInputElement>) => void
}

export function Radio({ label, description, checked, disabled, onChange, name, value }: RadioProps) {
  return (
    <label className={'sb-check sb-check--radio' + (disabled ? ' sb-check--disabled' : '')}>
      <input type='radio' name={name} value={value} checked={!!checked} disabled={disabled} onChange={onChange} />
      <span className='sb-check__box' />
      {(label || description) && (
        <span>
          {label}
          {description && <span className='sb-check__desc'>{description}</span>}
        </span>
      )}
    </label>
  )
}
