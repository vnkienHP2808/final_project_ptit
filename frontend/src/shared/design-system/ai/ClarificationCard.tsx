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
  /** Tiêu đề khối; hộp chọn sản phẩm dùng tiêu đề riêng để không lẫn với câu hỏi bổ sung dữ kiện */
  title?: string
}

/** "Câu dẫn:\n- mục 1;\n- mục 2." → câu dẫn đậm, các mục là danh sách chữ thường (góp ý 16/11: in đậm cả khối) */
function renderQuestion(question: ReactNode): ReactNode {
  if (typeof question !== 'string' || !/\n\s*-\s/.test(question)) return question
  const lines = question.split('\n').filter((l) => l.trim())
  const lead = lines.filter((l) => !/^\s*-\s/.test(l))
  const items = lines.filter((l) => /^\s*-\s/.test(l)).map((l) => l.replace(/^\s*-\s+/, ''))
  return (
    <>
      {lead.length > 0 && <span>{lead.join(' ')}</span>}
      <ul className='sb-clarify__list'>
        {items.map((item, i) => (
          <li key={i}>{item}</li>
        ))}
      </ul>
    </>
  )
}

export function ClarificationCard({
  question,
  options = [],
  value,
  onSelect,
  hint = 'Chọn một phương án hoặc trả lời trong ô bên dưới.',
  disabled = false,
  title = 'Trợ lý cần bổ sung thông tin'
}: ClarificationCardProps) {
  return (
    <div className='sb-clarify' role='group' aria-label={title}>
      <span className='sb-clarify__head'>
        <Icon name='question-circle' size={13} />
        {title}
      </span>
      <div className='sb-clarify__q'>{renderQuestion(question)}</div>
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
