import { useCallback, useId, useLayoutEffect, useRef, useState, type ReactNode, type Ref } from 'react'
import { Icon } from '../core/Icon'
import type { IconName } from '../core/icon-map'

/** Chiều cao tối đa của ô nhập (px, khoảng 8 dòng); cao hơn thì cuộn trong ô */
const COMPOSER_MAX_HEIGHT = 200
const KEY_HINT = 'Enter để gửi · Shift + Enter xuống dòng'

/**
 * Question input for the assistant (Enter sends, Shift+Enter new line). Kiểu Claude: một khung bo tròn, ô nhập một dòng
 * tự cao theo nội dung, nút gửi tròn nằm trong khung. Gợi ý phím chỉ dành cho trình đọc màn hình; `hint`/`tools` khi
 * truyền vào thì hiện thành một hàng nhỏ dưới ô nhập.
 */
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
  hint,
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
  const hintId = useId()
  const box = useRef<HTMLTextAreaElement | null>(null)
  // Gắn cả ref nội bộ (để tự co giãn) lẫn ref của nơi dùng
  const setRef = useCallback(
    (el: HTMLTextAreaElement | null) => {
      box.current = el
      if (typeof inputRef === 'function') inputRef(el)
      else if (inputRef) inputRef.current = el
    },
    [inputRef]
  )
  // Ô nhập cao theo nội dung (một dòng khi trống), tối đa COMPOSER_MAX_HEIGHT rồi cuộn
  useLayoutEffect(() => {
    const el = box.current
    if (!el) return
    el.style.height = 'auto'
    const full = el.scrollHeight
    el.style.height = full ? `${Math.min(full, COMPOSER_MAX_HEIGHT)}px` : ''
    el.style.overflowY = full > COMPOSER_MAX_HEIGHT ? 'auto' : 'hidden'
  }, [v])
  // Chỉ có nút công cụ (đính kèm): một hàng duy nhất, đính kèm bên trái, ô nhập giữa, gửi bên phải.
  // Có thêm chữ gợi ý: ô nhập trọn hàng trên, hàng dưới gồm công cụ, gợi ý và nút gửi.
  const hasBar = Boolean(hint)
  const inlineTools = tools && !hint
  const sendButton = (
    <button
      type='submit'
      className='sb-composer__send'
      disabled={!v.trim() || busy || disabled}
      aria-label='Gửi câu hỏi'
    >
      {busy ? <span className='sb-spinner' style={{ width: 14, height: 14 }} /> : <Icon name='arrow-up' size={16} />}
    </button>
  )
  return (
    <form
      className={
        'sb-composer' + (hasBar ? ' sb-composer--with-bar' : '') + (inlineTools ? ' sb-composer--with-tools' : '')
      }
      onSubmit={(e) => {
        e.preventDefault()
        send()
      }}
    >
      <div className='sb-composer__row'>
        {inlineTools && <div className='sb-composer__tools'>{tools}</div>}
        <textarea
          ref={setRef}
          rows={1}
          value={v}
          placeholder={placeholder}
          disabled={disabled}
          aria-label='Câu hỏi'
          aria-describedby={hintId}
          onChange={(e) => set(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault()
              send()
            }
          }}
        />
        {!hasBar && sendButton}
      </div>
      {hasBar && (
        <div className='sb-composer__bar'>
          {/* nút công cụ nằm ngoài phần gợi ý: phần gợi ý cắt chữ tràn (overflow: hidden), cắt luôn viền focus của nút */}
          {tools}
          <span className='sb-composer__hint'>{hint}</span>
          {sendButton}
        </div>
      )}
      <span id={hintId} className='sr-only'>
        {KEY_HINT}
      </span>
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
