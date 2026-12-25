import { forwardRef, useState } from 'react'
import { Icon } from '../core/Icon'
import { Input, type InputProps } from '../forms/Input'

export type PasswordInputProps = Omit<InputProps, 'type' | 'suffix'>

export const PasswordInput = forwardRef<HTMLInputElement, PasswordInputProps>(function PasswordInput(
  { icon = 'lock', autoComplete = 'current-password', ...rest },
  ref
) {
  const [visible, setVisible] = useState(false)
  return (
    <Input
      ref={ref}
      {...rest}
      icon={icon}
      autoComplete={autoComplete}
      type={visible ? 'text' : 'password'}
      suffix={
        <button
          type='button'
          className='sb-input__toggle'
          aria-label={visible ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
          aria-pressed={visible}
          onClick={() => setVisible((v) => !v)}
          disabled={rest.disabled}
        >
          <Icon name={visible ? 'eye-invisible' : 'eye'} size={14} />
        </button>
      }
    />
  )
})
