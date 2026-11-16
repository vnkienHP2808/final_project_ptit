import { useState, type ReactNode, type Ref } from 'react'
import { Icon } from '../core/Icon'
import type { IconName } from '../core/icon-map'

/** Question input for the assistant (Enter sends, Shift+Enter new line). */
export interface ComposerProps {
  value?: string
  onChange?: (v: string) => void
  onSubmit?: (v: string) => void
  placeholder?: string
  disabled?: boolean
  /** Waiting for an answer — disables send, shows spinner */
  busy?: boolean
  hint?: ReactNode
  /** Small controls left of the hint (attach product…) */
  tools?: ReactNode
  /** Ô nhập, để nơi dùng đưa con trỏ vào (ví dụ sau khi chèn mẫu điền số liệu) */
  inputRef?: Ref<HTMLTextAreaElement>
}

export function Composer({
  value,
  onChange,
  onSubmit,
  placeholder = 'Hỏi về thuế, kế toán; có thể nhập tên hoặc SKU sản phẩm…',
  disabled = false,
  busy = false,
  hint = 'Enter để gửi · Shift + Enter xuống dòng',
  tools,
  inputRef
}: ComposerProps) {
  const [inner, setInner] = useState('')
  const v = value !== undefined ? value : inner
  const set = (x: string) => (onChange ? onChange(x) : setInner(x))
  const send = () => {
    if (!v.trim() || busy || disabled) return
    onSubmit?.(v.trim())
    if (value === undefined) setInner('')
  }
  return (
    <form
      className='sb-composer'
      onSubmit={(e) => {
        e.preventDefault()
        send()
      }}
    >
      <textarea
        ref={inputRef}
        rows={2}
        value={v}
        placeholder={placeholder}
        disabled={disabled}
        aria-label='Câu hỏi'
        onChange={(e) => set(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault()
            send()
          }
        }}
      />
      <div className='sb-composer__bar'>
        <span className='sb-composer__hint'>
          {tools}
          {hint}
        </span>
        <button
          type='submit'
          className='sb-composer__send'
          disabled={!v.trim() || busy || disabled}
          aria-label='Gửi câu hỏi'
        >
          {busy ? <span className='sb-spinner' style={{ width: 14, height: 14 }} /> : <Icon name='send' size={15} />}
        </button>
      </div>
    </form>
  )
}

export interface TypingIndicatorProps {
  label?: string
}

export function TypingIndicator({ label = 'Đang tra cứu văn bản…' }: TypingIndicatorProps) {
  return (
    <div className='sb-typing' role='status'>
      <i />
      <i />
      <i />
      <span>{label}</span>
    </div>
  )
}

export interface StarterPrompt {
  title: string
  hint?: string
  icon?: IconName
  question?: string
}

export interface StarterPromptsProps {
  items: StarterPrompt[]
  onPick?: (p: StarterPrompt) => void
}

export function StarterPrompts({ items = [], onPick }: StarterPromptsProps) {
  return (
    <div className='sb-starters'>
      {items.map((s, i) => (
        <button key={i} type='button' className='sb-starter' onClick={() => onPick?.(s)}>
          <span className='sb-starter__icon'>
            <Icon name={s.icon || 'message'} size={14} />
          </span>
          <span>
            <strong>{s.title}</strong>
            {s.hint && <small>{s.hint}</small>}
          </span>
        </button>
      ))}
    </div>
  )
}
