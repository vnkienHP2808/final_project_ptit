import type { CSSProperties, ReactNode } from 'react'
import { Icon } from '../core/Icon'
import { IconButton } from '../core/IconButton'

/** Right-side (400px) assistant conversation panel, or the body of the dedicated assistant page. */
export interface AIPanelProps {
  /** panel = 400px right rail with header; page = fills the assistant page */
  variant?: 'panel' | 'page'
  /** Chuỗi thì dùng luôn làm aria-label của vùng panel */
  title?: ReactNode
  subtitle?: ReactNode
  /** ContextChip(s) describing what is being discussed */
  context?: ReactNode
  actions?: ReactNode
  onClose?: () => void
  /** Open the full assistant page with this conversation */
  onExpand?: () => void
  /** Khóa nút mở trang Trợ lý (vd. đang chờ câu trả lời) */
  expandDisabled?: boolean
  /** Usually <Composer/> */
  composer?: ReactNode
  disclaimer?: ReactNode
  style?: CSSProperties
  /** AIMessage list */
  children?: ReactNode
}

export function AIPanel({
  variant = 'panel',
  title = 'Trợ lý thuế & kế toán',
  subtitle = 'Trả lời kèm căn cứ pháp lý',
  context,
  actions,
  onClose,
  onExpand,
  expandDisabled = false,
  composer,
  disclaimer = 'Trợ lý có thể sai. Kiểm tra nguồn trích dẫn trước khi áp dụng.',
  children,
  style
}: AIPanelProps) {
  return (
    <section
      className={'sb-aipanel' + (variant === 'page' ? ' sb-aipanel--page' : '')}
      aria-label={typeof title === 'string' ? title : undefined}
      style={style}
    >
      {variant === 'panel' && (
        <div className='sb-aipanel__head'>
          <span className='sb-aipanel__mark'>
            <Icon name='robot' />
          </span>
          <div className='sb-aipanel__title'>
            {title}
            <small>{subtitle}</small>
          </div>
          {actions}
          {onExpand && (
            <IconButton icon='expand' label='Mở trang Trợ lý' size='sm' disabled={expandDisabled} onClick={onExpand} />
          )}
          {onClose && <IconButton icon='close' label='Đóng' size='sm' tooltip={false} onClick={onClose} />}
        </div>
      )}
      {context && <div className='sb-aipanel__context'>{context}</div>}
      <div className='sb-aipanel__log' role='log' aria-live='polite'>
        {children}
      </div>
      {composer && (
        <div className='sb-aipanel__foot'>
          {composer}
          {disclaimer && <p className='sb-aipanel__disclaimer'>{disclaimer}</p>}
        </div>
      )}
    </section>
  )
}
