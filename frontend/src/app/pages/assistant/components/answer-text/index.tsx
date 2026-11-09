import type { ReactNode } from 'react'
import { CitationRef } from '@/shared/design-system'
import type { CitationGroup } from '../../assistant.type'

interface AnswerTextProps {
  text: string
  citations: CitationGroup[]
  onCitation: (group: CitationGroup) => void
}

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

type Block = { type: 'p'; lines: string[] } | { type: 'ul' | 'ol'; items: string[] }

function toBlocks(text: string): Block[] {
  const blocks: Block[] = []
  for (const line of text.replace(/\r\n/g, '\n').split('\n')) {
    const last = blocks[blocks.length - 1]
    if (!line.trim()) {
      blocks.push({ type: 'p', lines: [] })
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
  return blocks.filter((b) => (b.type === 'p' ? b.lines.length > 0 : b.items.length > 0))
}

/** Hiện câu trả lời: đoạn, danh sách, chữ đậm và nhãn [C1] bấm được để mở nguồn */
const AnswerText = ({ text, citations, onCitation }: AnswerTextProps) => (
  <>
    {toBlocks(text).map((block, bi) => {
      if (block.type === 'p') {
        return (
          <p key={bi}>
            {block.lines.map((line, li) => (
              <span key={li}>
                {li > 0 && <br />}
                {renderInline(line, citations, onCitation)}
              </span>
            ))}
          </p>
        )
      }
      const List = block.type
      return (
        <List key={bi}>
          {block.items.map((item, ii) => (
            <li key={ii}>{renderInline(item, citations, onCitation)}</li>
          ))}
        </List>
      )
    })}
  </>
)

export default AnswerText
