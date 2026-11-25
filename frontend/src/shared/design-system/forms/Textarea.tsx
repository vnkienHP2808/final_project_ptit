import { forwardRef, type TextareaHTMLAttributes } from 'react'

export interface TextareaProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  error?: boolean
}

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaProps>(function Textarea(
  { error, className = '', style, ...rest },
  ref
) {
  return (
    <textarea
      ref={ref}
      className={'sb-textarea ' + className}
      style={{ borderColor: error ? 'var(--red-500)' : undefined, ...style }}
      aria-invalid={error ? true : undefined}
      {...rest}
    />
  )
})
