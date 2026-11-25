import { Link } from 'react-router-dom'
import { Skeleton, StateView } from '@/shared/design-system'
import type { LegalReading, LegalReadingAppendix } from '@/shared/types/legal.type'
import { RELATION_LABELS } from '@/app/pages/legal/legal.constant'
import { documentTypeLabel, formatDay } from '@/app/pages/legal/legal.util'
import { articleAnchor, longDate, titleWithoutType, type Mark } from '../legal-reader.util'
import BlockText, { type LinkContext } from './block-text'

type BlockMarks = Record<string, { start: number; end: number; mark: Mark }[]>

interface ReaderPaperProps {
  data: LegalReading
  /** null: văn bản chính; khác: phụ lục đang mở */
  appendix: LegalReadingAppendix | null
  appendixText?: string
  appendixLoading: boolean
  appendixError: string | null
  marks: BlockMarks
  focusedBlock: string | null
  links: LinkContext
  onArticleLink: (path: string) => void
}

const NO_MARKS: BlockMarks[string] = []

/** Đầu văn bản theo thể thức: cơ quan ban hành và số hiệu bên trái, quốc hiệu, tiêu ngữ và ngày bên phải */
const Letterhead = ({ data }: { data: LegalReading }) => {
  const doc = data.document
  const date = longDate(doc.issued_date)
  return (
    <header className='legal-paper__letterhead'>
      <div>
        <strong>{doc.issuer?.toUpperCase()}</strong>
        <div className='legal-paper__rule' />
        <div>Số: {doc.document_number}</div>
      </div>
      <div>
        <strong>CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM</strong>
        <strong>Độc lập - Tự do - Hạnh phúc</strong>
        <div className='legal-paper__rule' />
        {date && <div className='legal-paper__date'>{date[0].toUpperCase() + date.slice(1)}</div>}
      </div>
    </header>
  )
}

const ReaderPaper = ({
  data,
  appendix,
  appendixText,
  appendixLoading,
  appendixError,
  marks,
  focusedBlock,
  links,
  onArticleLink
}: ReaderPaperProps) => {
  const doc = data.document
  const hasArticles = data.blocks.some((b) => b.kind === 'article')
  const typeLabel = documentTypeLabel(doc.document_type)

  if (appendix) {
    return (
      <article className='legal-paper' aria-label={appendix.label}>
        <p className='legal-paper__appendix-note'>
          Bảng biểu hiển thị dạng chữ; xem <strong>Văn bản gốc</strong> để thấy đúng định dạng.
        </p>
        {appendixLoading && appendixText === undefined ? (
          <Skeleton lines={12} />
        ) : appendixError ? (
          <StateView kind='error' compact title='Không tải được phụ lục' description={appendixError} />
        ) : (
          <section id={`block-${appendix.chunk_id}`} className='legal-paper__article legal-paper__text'>
            <BlockText
              content={appendixText ?? ''}
              article={false}
              marks={marks[appendix.chunk_id] ?? NO_MARKS}
              links={links}
              onArticleLink={onArticleLink}
            />
          </section>
        )}
      </article>
    )
  }

  return (
    <article className='legal-paper' aria-label={`Toàn văn ${doc.document_number}`}>
      {hasArticles && (
        <>
          {doc.issuer && <Letterhead data={data} />}
          <h1 className='legal-paper__type'>{typeLabel.toUpperCase()}</h1>
          <p className='legal-paper__title'>{titleWithoutType(doc.title, typeLabel)}</p>
          {data.preamble.length > 0 && (
            <div className='legal-paper__preamble'>
              {data.preamble.map((line, i) => (
                <p key={i}>{line}</p>
              ))}
            </div>
          )}
        </>
      )}
      {data.blocks.map((block, index) => {
        if (block.kind === 'chapter')
          return (
            <h2 key={`h${index}`} className='legal-paper__chapter'>
              <span>{block.label?.toUpperCase()}</span>
              {block.title && <span>{block.title}</span>}
            </h2>
          )
        if (block.kind === 'section')
          return (
            <h3 key={`h${index}`} className='legal-paper__section'>
              {block.label}
              {block.title ? `. ${block.title}` : ''}
            </h3>
          )
        const id = block.chunk_id ?? `b${index}`
        const isArticle = block.kind === 'article'
        return (
          <section
            key={id}
            id={isArticle && block.path ? articleAnchor(block.path) : `block-${id}`}
            data-block={id}
            className={
              'legal-paper__article' +
              (isArticle ? '' : ' legal-paper__text') +
              (focusedBlock === id ? ' is-focused' : '')
            }
          >
            {block.amended_by.map((a) => (
              <div key={a.document_id} className='legal-paper__amended'>
                Điều này {RELATION_LABELS[a.relation_type].incoming.toLowerCase()}{' '}
                <Link to={`/legal/read/${a.document_id}`}>{a.document_number}</Link>
                {a.effective_from ? ` (từ ${formatDay(a.effective_from)})` : ''}
              </div>
            ))}
            <BlockText
              content={block.content ?? ''}
              article={isArticle}
              marks={marks[id] ?? NO_MARKS}
              links={links}
              onArticleLink={onArticleLink}
            />
          </section>
        )
      })}
    </article>
  )
}

export default ReaderPaper
export type { BlockMarks }
