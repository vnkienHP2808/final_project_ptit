import type { ReactNode } from 'react'
import { Icon } from '../core/Icon'

export interface CitationItem {
  id?: string
  /** Display number matching inline refs */
  n?: number
  /** Document number + title, e.g. "Nghị định 72/2024/NĐ-CP" */
  document: ReactNode
  /** Article/clause, e.g. "Điều 1, khoản 1" */
  location?: ReactNode
  /** "Còn hiệu lực" | "Hết hiệu lực" | "Sắp có hiệu lực" */
  validity?: string
}

export interface CitationRefProps {
  n: number
  onClick?: () => void
}

/** Inline numbered reference inside answer text */
export function CitationRef({ n, onClick }: CitationRefProps) {
  return (
    <button type='button' className='sb-cite-inline' onClick={onClick} aria-label={'Nguồn ' + n}>
      {n}
    </button>
  )
}

/** Legal citations: list of source documents that open the quoted text in a SidePanel. Blue, never cyan. */
export interface CitationListProps {
  citations: CitationItem[]
  onOpen?: (c: CitationItem) => void
  label?: ReactNode
}

export function CitationList({ citations = [], onOpen, label = 'Căn cứ pháp lý' }: CitationListProps) {
  if (!citations.length) return null
  return (
    <div className='sb-cites'>
      <span className='sb-cites__label'>
        <Icon name='book' size={12} />
        {label} ({citations.length})
      </span>
      {citations.map((c, i) => (
        <button key={c.id || i} type='button' className='sb-cite' onClick={() => onOpen?.(c)}>
          <span className='sb-cite__num'>{c.n || i + 1}</span>
          <span className='sb-cite__body'>
            <span className='sb-cite__doc'>{c.document}</span>
            {c.location && <span className='sb-cite__loc'>{c.location}</span>}
          </span>
          {c.validity && (
            <span
              className='sb-cite__state'
              style={{ color: c.validity === 'Còn hiệu lực' ? 'var(--green-700)' : 'var(--amber-700)' }}
            >
              {c.validity}
            </span>
          )}
          <Icon name='right' size={10} style={{ color: 'var(--slate-400)', marginTop: 5 }} />
        </button>
      ))}
    </div>
  )
}
