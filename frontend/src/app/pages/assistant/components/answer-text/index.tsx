import type { ReactNode } from 'react'
import { CitationRef } from '@/shared/design-system'
import type { CitationGroup } from '../../assistant.type'

interface AnswerTextProps {
  text: string
  citations: CitationGroup[]
  onCitation: (group: CitationGroup) => void
  /** Đang hiện dần: con trỏ nhấp nháy ở cuối chữ đang viết */
  caret?: boolean
}

const Caret = () => <span className='sb-caret' aria-hidden='true' />

// Câu trả lời của AI là văn bản thuần có vài dấu markdown: đoạn cách nhau bằng dòng trống, dòng "- " là gạch đầu dòng,
// "1. " là danh sách số, **đậm**, và nhãn trích dẫn [C1]. Chỉ dựng đúng chừng đó thẻ, không render HTML từ server.
const INLINE = /(\*\*[^*]+\*\*|\[C\d+\])/g
const BULLET = /^\s*[-*•]\s+/
const NUMBERED = /^\s*\d+[.)]\s+/

function renderInline(text: string, citations: CitationGroup[], onCitation: AnswerTextProps['onCitation']) {
  return text.split(INLINE).map((part, i): ReactNode => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4)
      return <strong key={i}>{part.slice(2, -2)}</strong>
    const label = /^\[(C\d+)\]$/.exec(part)?.[1]
    if (label) {
      const group = citations.find((c) => c.label === label)
      if (group?.n !== undefined) {
        return <CitationRef key={i} n={group.n} onClick={() => onCitation(group)} />
      }
    }
    return part
  })
}

type Block =
  | { type: 'p'; lines: string[] }
  | { type: 'ul' | 'ol'; items: string[] }
  | { type: 'table'; rows: string[][] }

const TABLE_ROW = /^\s*\|.*\|\s*$/
const TABLE_RULE = /^\s*\|(\s*:?-{3,}:?\s*\|)+\s*$/
const cells = (line: string) =>
  line
    .trim()
    .replace(/^\||\|$/g, '')
    .split('|')
    .map((c) => c.trim())

function toBlocks(text: string): Block[] {
  const blocks: Block[] = []
  for (const line of text.replace(/\r\n/g, '\n').split('\n')) {
    const last = blocks[blocks.length - 1]
    if (!line.trim()) {
      blocks.push({ type: 'p', lines: [] })
      continue
    }
    if (TABLE_ROW.test(line)) {
      if (TABLE_RULE.test(line)) continue
      if (last && last.type === 'table') last.rows.push(cells(line))
      else blocks.push({ type: 'table', rows: [cells(line)] })
      continue
    }
    const listType = BULLET.test(line) ? 'ul' : NUMBERED.test(line) ? 'ol' : null
    if (listType) {
      const item = line.replace(listType === 'ul' ? BULLET : NUMBERED, '')
      if (last && last.type === listType) last.items.push(item)
      else blocks.push({ type: listType, items: [item] })
    } else if (last && last.type === 'p') {
      last.lines.push(line)
    } else {
      blocks.push({ type: 'p', lines: [line] })
    }
  }
  return blocks.filter((b) =>
    b.type === 'p' ? b.lines.length > 0 : b.type === 'table' ? b.rows.length > 0 : b.items.length > 0
  )
}

/** Hiện câu trả lời: đoạn, danh sách, chữ đậm và nhãn [C1] bấm được để mở nguồn */
const AnswerText = ({ text, citations, onCitation, caret = false }: AnswerTextProps) => {
  const blocks = toBlocks(text)
  const last = blocks.length - 1
  return (
    <>
      {blocks.map((block, bi) => {
        const tail = caret && bi === last
        if (block.type === 'p') {
          return (
            <p key={bi}>
              {block.lines.map((line, li) => (
                <span key={li}>
                  {li > 0 && <br />}
                  {renderInline(line, citations, onCitation)}
                </span>
              ))}
              {tail && <Caret />}
            </p>
          )
        }
        if (block.type === 'table') {
          const [head, ...body] = block.rows
          return (
            <table key={bi} className='sb-answer-table'>
              <thead>
                <tr>
                  {head.map((c, ci) => (
                    <th key={ci}>{renderInline(c, citations, onCitation)}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {body.map((row, ri) => (
                  <tr key={ri}>
                    {row.map((c, ci) => (
                      <td key={ci}>{renderInline(c, citations, onCitation)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          )
        }
        const List = block.type
        return (
          <List key={bi}>
            {block.items.map((item, ii) => (
              <li key={ii}>
                {renderInline(item, citations, onCitation)}
                {tail && ii === block.items.length - 1 && <Caret />}
              </li>
            ))}
          </List>
        )
      })}
    </>
  )
}

export default AnswerText
