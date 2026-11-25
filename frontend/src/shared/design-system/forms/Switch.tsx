import type { ChangeEvent, ReactNode } from 'react'

export interface SwitchProps {
  label?: ReactNode
  checked?: boolean
  disabled?: boolean
  onChange?: (e: ChangeEvent<HTMLInputElement>) => void
}

export function Switch({ label, checked, disabled, onChange }: SwitchProps) {
  return (
    <label
      className='sb-switch'
      style={{ cursor: disabled ? 'not-allowed' : undefined, color: disabled ? 'var(--text-disabled)' : undefined }}
    >
      <input type='checkbox' role='switch' checked={!!checked} disabled={disabled} onChange={onChange} />
      <span className='sb-switch__track' />
      {label && <span>{label}</span>}
    </label>
  )
}
