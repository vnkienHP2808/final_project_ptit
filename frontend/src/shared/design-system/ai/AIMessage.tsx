import type { ReactNode } from 'react'
import { Icon } from '../core/Icon'
import { IconButton } from '../core/IconButton'
import { StatusBadge } from '../core/StatusBadge'
import { CitationList, type CitationItem } from './CitationList'

export type AIAnswerStatus = 'answered' | 'needs_clarification' | 'insufficient_evidence' | 'out_of_scope' | 'error'

/** One turn in the assistant conversation: user bubble on the right, assistant card on the left. */
export interface AIMessageProps {
  role?: 'user' | 'assistant'
  author?: ReactNode
  /** HH:mm */
  time?: string
  /** Answer outcome — drives the status badge */
  status?: AIAnswerStatus
  citations?: CitationItem[]
  onCitation?: (c: CitationItem) => void
  /** Above the prose: the ThinkingPanel of what the assistant did */
  thinking?: ReactNode
  /** Answer prose (p, ul, strong, CitationRef) */
  children?: ReactNode
  /** Structured blocks after the prose: ClarificationCard, CalculationCard, LimitationNote, AISuggestion */
  extra?: ReactNode
  feedback?: boolean
  onFeedback?: (helpful: boolean) => void
  /** Phản hồi đã gửi (true = đúng, false = cần xem lại): nút đang chọn có aria-pressed="true" */
  feedbackValue?: boolean | null
  /** Khóa hai nút phản hồi (đang gửi) */
  feedbackDisabled?: boolean
  /** Bấm nút "Sao chép" */
  onCopy?: () => void
}

export function AIMessage({
  role = 'assistant',
  author,
  time,
  status,
  citations,
  onCitation,
  thinking,
  children,
  extra,
  feedback = true,
  onFeedback,
  feedbackValue,
  feedbackDisabled = false,
  onCopy
}: AIMessageProps) {
  if (role === 'user') {
    return (
      <article className='sb-msg sb-msg--user'>
        <div className='sb-msg__meta'>
          <span className='sb-msg__who'>{author || 'Anh/chị'}</span>
          {time && <span className='sb-num'>{time}</span>}
        </div>
        <div className='sb-msg__bubble'>{children}</div>
      </article>
    )
  }
  const chosen = feedbackValue === true || feedbackValue === false
  return (
    <article className='sb-msg sb-msg--assistant'>
      <div className='sb-msg__meta'>
        <span className='sb-msg__who'>
          <span className='sb-msg__who-mark'>
            <Icon name='robot' />
          </span>
          {author || 'Trợ lý AI'}
        </span>
        {time && <span className='sb-msg__time'>{time}</span>}
      </div>
      <div className='sb-msg__bubble'>
        {thinking}
        {children && <div className='sb-msg__answer'>{children}</div>}
        {extra}
        {citations && citations.length > 0 && <CitationList citations={citations} onOpen={onCitation} />}
        {(status || feedback) && (
          <div className='sb-msg__foot'>
            {status && <StatusBadge kind='ai' status={status} size='sm' />}
            {feedback && (
              <span className='sb-msg__feedback'>
                <IconButton icon='copy' label='Sao chép' size='sm' onClick={() => onCopy?.()} />
                <IconButton
                  icon='check-circle'
                  label='Đúng / Hữu ích'
                  size='sm'
                  aria-pressed={chosen ? feedbackValue === true : undefined}
                  disabled={feedbackDisabled}
                  onClick={() => onFeedback?.(true)}
                />
                <IconButton
                  icon='exclamation-circle'
                  label='Cần xem lại'
                  size='sm'
                  aria-pressed={chosen ? feedbackValue === false : undefined}
                  disabled={feedbackDisabled}
                  onClick={() => onFeedback?.(false)}
                />
              </span>
            )}
          </div>
        )}
      </div>
    </article>
  )
}
