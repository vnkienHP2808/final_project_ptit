import type { ReactNode } from 'react'
import { IconButton } from '../core/IconButton'
import { StatusBadge } from '../core/StatusBadge'
import { AssistantAvatar } from './AssistantMascot'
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
  /** Hàng thu gọn lưu ý và căn cứ (AnswerDetails), sau extra */
  details?: ReactNode
  feedback?: boolean
  onFeedback?: (helpful: boolean) => void
  /** Phản hồi đã gửi (true = đúng, false = cần xem lại): nút đang chọn có aria-pressed="true" */
  feedbackValue?: boolean | null
  /** Khóa hai nút phản hồi (đang gửi) */
  feedbackDisabled?: boolean
  /** Bấm nút "Sao chép" */
  onCopy?: () => void
  /** Tin vừa tới: các khối hiện dần lên (mờ → rõ) khi xuất hiện; tin trong lịch sử thì không */
  entering?: boolean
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
  details,
  feedback = true,
  onFeedback,
  feedbackValue,
  feedbackDisabled = false,
  onCopy,
  entering = false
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
    <article className={'sb-msg sb-msg--assistant' + (entering ? ' sb-msg--entering' : '')}>
      <div className='sb-msg__meta'>
        <span className='sb-msg__who'>
          <AssistantAvatar size={36} />
          {author || 'Trợ lý AI'}
        </span>
        {time && <span className='sb-msg__time'>{time}</span>}
      </div>
      <div className='sb-msg__bubble'>
        {thinking}
        {children && <div className='sb-msg__answer'>{children}</div>}
        {extra}
        {details}
        {citations && citations.length > 0 && <CitationList citations={citations} onOpen={onCitation} />}
        {(status || feedback) && (
          <div className='sb-msg__foot'>
            {/* Trạng thái chỉ cho trình đọc màn hình: khối cần bổ sung / chưa đủ căn cứ / ngoài phạm vi đã nói điều
                đó trên màn hình, nhãn màu ở cuối câu trả lời chỉ thừa (góp ý 16/11, như Claude) */}
            {status && (
              <span className='sr-only'>
                <StatusBadge kind='ai' status={status} size='sm' />
              </span>
            )}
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
