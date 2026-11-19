import { memo, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import {
  articleAnchor,
  findLinks,
  pieces,
  splitLines,
  type Mark,
  type Piece,
  type ReaderLink
} from '../legal-reader.util'

interface LinkContext {
  articlePaths: Set<string>
  references: Record<string, string>
  ownNumber: string
}

interface BlockTextProps {
  content: string
  /** Toàn văn một Điều: dòng đầu là tiêu đề, Khoản/Điểm thụt đầu dòng */
  article: boolean
  /** Vùng tô theo vị trí trong `content` */
  marks: { start: number; end: number; mark: Mark }[]
  links: LinkContext
  onArticleLink: (path: string) => void
}

const markClass = (marks: Mark[]) =>
  marks.includes('current') ? 'is-current' : marks.includes('match') ? 'is-match' : 'is-focus'

const renderPiece = (piece: Piece, key: number, onArticleLink: (path: string) => void): ReactNode => {
  let node: ReactNode = piece.text
  if (piece.marks.length)
    node = (
      <mark className={markClass(piece.marks)} data-current={piece.marks.includes('current') || undefined}>
        {node}
      </mark>
    )
  const link: ReaderLink | undefined = piece.link
  if (link?.kind === 'document')
    return (
      <Link key={key} className='legal-ref' to={`/legal/read/${link.documentId}`} title={`Mở ${link.number}`}>
        {node}
      </Link>
    )
  if (link?.kind === 'article')
    return (
      <a
        key={key}
        className='legal-ref'
        href={`#${articleAnchor(link.path)}`}
        onClick={(e) => {
          e.preventDefault()
          onArticleLink(link.path)
        }}
      >
        {node}
      </a>
    )
  return <span key={key}>{node}</span>
}

/** Chữ của một khối (Điều, đoạn toàn văn, phụ lục) với dẫn chiếu bấm được và vùng tô */
const BlockText = memo(function BlockText({ content, article, marks, links, onArticleLink }: BlockTextProps) {
  return (
    <>
      {splitLines(content, article).map((line) => {
        const end = line.start + line.text.length
        const lineMarks = marks
          .filter((m) => m.start < end && m.end > line.start)
          .map((m) => ({ start: m.start - line.start, end: m.end - line.start, mark: m.mark }))
        // Tiêu đề Điều không tự dẫn chiếu tới chính nó
        const lineLinks =
          line.kind === 'heading' ? [] : findLinks(line.text, links.articlePaths, links.references, links.ownNumber)
        return (
          <p key={line.start} className={`is-${line.kind}`}>
            {pieces(line.text, lineLinks, lineMarks).map((p, i) => renderPiece(p, i, onArticleLink))}
          </p>
        )
      })}
    </>
  )
})

export default BlockText
export type { LinkContext }
