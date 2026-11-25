import { useId, useState } from 'react'
import { Icon } from '../core/Icon'
import type { CitationItem } from './CitationList'
import { groupByDocument, groupByTopic } from './answer-groups'

/**
 * Lưu ý và căn cứ pháp lý của một câu trả lời, thu thành một hàng nút (spec 2026-11-16-ai-answer-compact §4.3).
 * Mỗi lúc mở một mục. Lưu ý gom theo loại thuế, căn cứ gom theo văn bản; bấm điều khoản thì mở nguồn.
 */
export interface AnswerDetailsProps {
  caveats?: string[]
  citations?: CitationItem[]
  onCitation?: (c: CitationItem) => void
  /** Panel hẹp: nút căn cứ không kèm số hiệu văn bản */
  compact?: boolean
}

type Section = 'caveats' | 'sources'

export function AnswerDetails({ caveats = [], citations = [], onCitation, compact = false }: AnswerDetailsProps) {
  const [open, setOpen] = useState<Section | null>(null)
  const id = useId()
  if (!caveats.length && !citations.length) return null
  const documents = groupByDocument(citations)
  const preview =
    documents
      .slice(0, 2)
      .map((d) => d.document)
      .join(', ') + (documents.length > 2 ? ` +${documents.length - 2}` : '')

  const toggle = (section: Section, icon: 'info-circle' | 'book', label: string, extra?: string) => (
    <button
      type='button'
      className='sb-details__toggle'
      aria-expanded={open === section}
      aria-controls={open === section ? `${id}-${section}` : undefined}
      onClick={() => setOpen((s) => (s === section ? null : section))}
    >
      <Icon name={icon} size={13} />
      <span>{label}</span>
      {extra && <span className='sb-details__preview'>{extra}</span>}
      <Icon name={open === section ? 'up' : 'down'} size={10} />
    </button>
  )

  return (
    <div className='sb-details'>
      <div className='sb-details__bar'>
        {caveats.length > 0 && toggle('caveats', 'info-circle', `${caveats.length} lưu ý`)}
        {citations.length > 0 &&
          toggle('sources', 'book', `Căn cứ: ${documents.length} văn bản`, compact ? undefined : preview)}
      </div>
      {open === 'caveats' && (
        <div id={`${id}-caveats`} className='sb-details__panel'>
          {groupByTopic(caveats).map((g, i) => (
            <div key={g.topic ?? `plain-${i}`} className='sb-details__group'>
              {g.topic && (
                <span className='sb-details__topic'>
                  {g.topic}
                  <span className='sb-details__count'>{g.items.length}</span>
                </span>
              )}
              <ul>
                {g.items.map((t, j) => (
                  <li key={j}>{t}</li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}
      {open === 'sources' && (
        <ul id={`${id}-sources`} className='sb-details__panel sb-details__docs'>
          {documents.map((d) => (
            <li key={d.document}>
              <span className='sb-details__doc'>{d.document}</span>
              <span className='sb-details__arts'>
                {d.items.map((c, j) => (
                  <button key={c.id ?? j} type='button' className='sb-details__art' onClick={() => onCitation?.(c)}>
                    {c.n !== undefined && <span className='sb-details__num'>{c.n}</span>}
                    {c.location ?? 'Mở nguồn'}
                  </button>
                ))}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
