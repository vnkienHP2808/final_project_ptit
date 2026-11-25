import type { CSSProperties, ReactNode } from 'react'
import { Icon } from '../core/Icon'

/** Label + control + hint/error wrapper. Errors are Vietnamese and sit directly under the control. */
export interface FieldProps {
  label?: ReactNode
  required?: boolean
  hint?: ReactNode
  /** Replaces hint when present */
  error?: ReactNode
  htmlFor?: string
  className?: string
  style?: CSSProperties
  children: ReactNode
}

export function Field({ label, required, hint, error, htmlFor, children, style, className = '' }: FieldProps) {
  return (
    <div className={'sb-field ' + className} style={style}>
      {label && (
        <label className='sb-field__label' htmlFor={htmlFor}>
          {label}
          {required && (
            <span className='sb-field__req' aria-hidden='true'>
              *
            </span>
          )}
        </label>
      )}
      {children}
      {error ? (
        <span className='sb-field__error' role='alert'>
          <Icon name='exclamation-circle' size={12} />
          {error}
        </span>
      ) : hint ? (
        <span className='sb-field__hint'>{hint}</span>
      ) : null}
    </div>
  )
}
