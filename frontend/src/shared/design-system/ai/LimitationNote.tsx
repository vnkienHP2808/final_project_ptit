import type { ReactNode } from 'react'
import { Icon } from '../core/Icon'

/** States the limits of an answer: assumptions, missing evidence, out-of-scope, or "needs expert review". */
export interface LimitationNoteProps {
  /** caveat = assumptions/limits · expert = needs professional review · scope = out of scope / insufficient evidence */
  kind?: 'caveat' | 'expert' | 'scope'
  title?: ReactNode
  items?: ReactNode[]
  children?: ReactNode
}

export function LimitationNote({ kind = 'caveat', title, items, children }: LimitationNoteProps) {
  const icon = kind === 'expert' ? 'safety' : kind === 'scope' ? 'stop' : 'info-circle'
  const defTitle =
    kind === 'expert'
      ? 'Cần chuyên gia kiểm tra trước khi sử dụng kết luận.'
      : kind === 'scope'
        ? 'Ngoài phạm vi thuế và kế toán.'
        : 'Lưu ý kèm câu trả lời'
  return (
    <div className={['sb-limit', kind !== 'caveat' && 'sb-limit--' + kind].filter(Boolean).join(' ')}>
      <span className='sb-limit__icon'>
        <Icon name={icon} />
      </span>
      <div>
        <strong style={{ fontWeight: 600 }}>{title || defTitle}</strong>
        {children && <div>{children}</div>}
        {items && (
          <ul>
            {items.map((t, i) => (
              <li key={i}>{t}</li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
