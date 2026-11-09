import type { ReactNode } from 'react'
import { Icon } from '../core/Icon'

export type ClarificationChoice = string | { value: string; label: string }

/** Amber block used when the assistant needs a fact before it can answer (status needs_clarification). */
export interface ClarificationCardProps {
  question: ReactNode
  /** Quick-reply choices */
  options?: ClarificationChoice[]
  value?: string
  onSelect?: (value: string) => void
  hint?: ReactNode
  /** Khóa các nút lựa chọn (đang chờ câu trả lời) */
  disabled?: boolean
}

export function ClarificationCard({
  question,
  options = [],
  value,
  onSelect,
  hint = 'Chọn một phương án hoặc trả lời trong ô bên dưới.',
  disabled = false
}: ClarificationCardProps) {
  return (
    <div className='sb-clarify' role='group' aria-label='Trợ lý cần bổ sung thông tin'>
      <span className='sb-clarify__head'>
        <Icon name='question-circle' size={13} />
        Trợ lý cần bổ sung thông tin
      </span>
      <div className='sb-clarify__q'>{question}</div>
      {options.length > 0 && (
        <div className='sb-clarify__opts'>
          {options.map((o) => {
            const v = typeof o === 'string' ? o : o.value
            const l = typeof o === 'string' ? o : o.label
            return (
              <button
                key={v}
                type='button'
                className='sb-clarify__opt'
                aria-pressed={value === v}
                disabled={disabled}
                onClick={() => onSelect?.(v)}
              >
                {l}
              </button>
            )
          })}
        </div>
      )}
      {hint && <span className='sb-clarify__hint'>{hint}</span>}
    </div>
  )
}
