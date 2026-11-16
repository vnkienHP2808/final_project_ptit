import type { ReactNode } from 'react'
import { Icon } from '../core/Icon'
import { buildFillTemplate, groupByTopic, splitClarification, topicShort } from './answer-groups'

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
  /** Bấm "Điền vào ô chat": nhận mẫu các số liệu cần điền (chỉ hiện khi có mục theo loại thuế) */
  onFill?: (template: string) => void
}

/**
 * "Câu dẫn:
- mục 1;
- mục 2." → câu dẫn đậm, các mục chữ thường (góp ý 16/11: in đậm cả khối).
 * Mục có tiền tố loại thuế ("Thuế GTGT: …") gom mỗi thuế một hàng; mục không tiền tố ở hàng "Chung" trên cùng
 * (spec 2026-11-16-ai-answer-compact §4.2).
 */
function renderQuestion(question: ReactNode): ReactNode {
  const parts = typeof question === 'string' ? splitClarification(question) : null
  if (!parts) return question
  const groups = groupByTopic(parts.items)
  const byTax = groups.some((g) => g.topic)
  return (
    <>
      {parts.lead && <span>{parts.lead}</span>}
      {byTax ? (
        <ul className='sb-clarify__groups'>
          {[...groups.filter((g) => !g.topic), ...groups.filter((g) => g.topic)].map((g) => (
            <li key={g.topic ?? 'chung'} className='sb-clarify__row'>
              <span className='sb-clarify__tax'>{g.topic ? topicShort(g.topic) : 'Chung'}</span>
              <span className='sb-clarify__items'>
                {g.items.map((item, i) => (
                  <span key={i}>{item}</span>
                ))}
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <ul className='sb-clarify__list'>
          {parts.items.map((item, i) => (
            <li key={i}>{item}</li>
          ))}
        </ul>
      )}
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
  title = 'Trợ lý cần bổ sung thông tin',
  onFill
}: ClarificationCardProps) {
  const template = onFill && typeof question === 'string' ? buildFillTemplate(question) : null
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
      {(hint || template) && (
        <div className='sb-clarify__foot'>
          {template && (
            <button type='button' className='sb-clarify__fill' disabled={disabled} onClick={() => onFill?.(template)}>
              <Icon name='edit' size={12} />
              Điền vào ô chat
            </button>
          )}
          {hint && <span className='sb-clarify__hint'>{hint}</span>}
        </div>
      )}
    </div>
  )
}
