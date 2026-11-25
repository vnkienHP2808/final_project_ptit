// Tiện ích thuần của trang đọc toàn văn: tách dòng Điều/Khoản/Điểm, dẫn chiếu bấm được, tìm trong văn bản.
// Vị trí là chỉ số chuỗi JS; chữ tiếng Việt đều trong BMP nên khớp với vị trí AI trả về (Python).

type LineKind = 'heading' | 'clause' | 'point' | 'para'

interface ReaderLine {
  kind: LineKind
  text: string
  /** Vị trí dòng trong toàn văn của khối */
  start: number
}

const CLAUSE = /^\d+[a-zđ]?\.\s/
const POINT = /^[a-zđ]\d*\)\s/

/** Toàn văn một Điều → các dòng; dòng đầu là tiêu đề Điều khi `article` */
const splitLines = (content: string, article: boolean): ReaderLine[] => {
  const lines: ReaderLine[] = []
  let start = 0
  content.split('\n').forEach((text, index) => {
    const kind: LineKind =
      article && index === 0 ? 'heading' : CLAUSE.test(text) ? 'clause' : POINT.test(text) ? 'point' : 'para'
    if (text.trim()) lines.push({ kind, text, start })
    start += text.length + 1
  })
  return lines
}

/** Bỏ dấu và chữ hoa từng ký tự, giữ nguyên độ dài để vị trí khớp với chuỗi gốc */
const fold = (text: string) =>
  Array.from(text, (c) => {
    const base = c.normalize('NFD').replace(/\p{M}/gu, '')
    return (base.length === 1 ? base : c).replace('đ', 'd').replace('Đ', 'D').toLowerCase()
  }).join('')

/** Các chỗ khớp [start, end) của câu tìm trong văn bản (không phân biệt dấu, hoa thường) */
const findMatches = (text: string, query: string): [number, number][] => {
  const q = fold(query.trim())
  if (q.length < 2) return []
  const hay = fold(text)
  const found: [number, number][] = []
  for (let i = hay.indexOf(q); i >= 0; i = hay.indexOf(q, i + q.length)) found.push([i, i + q.length])
  return found
}

type ReaderLink = { kind: 'article'; path: string } | { kind: 'document'; documentId: string; number: string }

interface LinkRange {
  start: number
  end: number
  link: ReaderLink
}

const DOC_TYPES = 'Luật|Bộ luật|Nghị định|Thông tư|Nghị quyết|Quyết định|Pháp lệnh|Văn bản hợp nhất|Công văn'
const REFERENCE = /(?:(?:điểm\s+[a-zđ]\s+)?khoản\s+\d+\s+)?Điều\s+(\d+[a-zđ]?)(?![\d\p{L}])/giu
const SAME_DOCUMENT = new RegExp(`^\\s*(?:của\\s+|tại\\s+)?(?:${DOC_TYPES})\\s+này\\b`, 'iu')
const OTHER_DOCUMENT = new RegExp(`(?:${DOC_TYPES})(?!\\s+này)|\\d+/\\d{4}/|\\d+/VBHN`, 'iu')
// Số hiệu văn bản như AI nhận: 126/2020/NĐ-CP, 67/2025/QH15, 113/VBHN-VPQH, 5744/CT-CS
const DOCUMENT_NUMBER = /(?<![\p{L}\d/])\d{1,5}\/(?:\d{4}\/)?[A-ZĐ][A-ZĐ0-9]*(?:-[A-ZĐ0-9]+)*(?![\p{L}\d/-])/gu

/**
 * Dẫn chiếu bấm được trong một dòng.
 * - "Điều N", "khoản K Điều N", "điểm a khoản K Điều N" thành link trong cùng văn bản khi theo sau là "… này", hoặc
 *   khi tới dấu chấm/chấm phẩy kế tiếp không nhắc văn bản nào khác. Có "của Luật …" hay số hiệu thì không gắn: thà
 *   thiếu link còn hơn link sai.
 * - Số hiệu văn bản có trong kho (`references`) thành link sang văn bản đó.
 */
const findLinks = (
  text: string,
  articlePaths: Set<string>,
  references: Record<string, string>,
  ownNumber: string
): LinkRange[] => {
  const links: LinkRange[] = []
  for (const m of text.matchAll(REFERENCE)) {
    const path = `Điều ${m[1]}`
    if (!articlePaths.has(path)) continue
    const start = m.index ?? 0
    const end = start + m[0].length
    const rest = text.slice(end)
    const stop = rest.search(/[.;]/)
    const clause = stop >= 0 ? rest.slice(0, stop) : rest
    if (SAME_DOCUMENT.test(rest) || !OTHER_DOCUMENT.test(clause))
      links.push({ start, end, link: { kind: 'article', path } })
  }
  for (const m of text.matchAll(DOCUMENT_NUMBER)) {
    const number = m[0]
    const documentId = references[number]
    if (!documentId || number === ownNumber) continue
    const start = m.index ?? 0
    links.push({ start, end: start + number.length, link: { kind: 'document', documentId, number } })
  }
  return links.sort((a, b) => a.start - b.start).filter((l, i, all) => i === 0 || l.start >= all[i - 1].end)
}

type Mark = 'focus' | 'match' | 'current'

interface Piece {
  text: string
  link?: ReaderLink
  marks: Mark[]
}

/** Cắt một dòng thành các mảnh theo mọi ranh giới của link và vùng tô (vị trí tính trong dòng) */
const pieces = (text: string, links: LinkRange[], marks: { start: number; end: number; mark: Mark }[]): Piece[] => {
  const cuts = new Set([0, text.length])
  for (const r of [...links, ...marks]) {
    cuts.add(Math.max(0, Math.min(text.length, r.start)))
    cuts.add(Math.max(0, Math.min(text.length, r.end)))
  }
  const points = [...cuts].sort((a, b) => a - b)
  const out: Piece[] = []
  for (let i = 0; i < points.length - 1; i++) {
    const [a, b] = [points[i], points[i + 1]]
    if (a === b) continue
    out.push({
      text: text.slice(a, b),
      link: links.find((l) => l.start <= a && b <= l.end)?.link,
      marks: marks.filter((m) => m.start <= a && b <= m.end).map((m) => m.mark)
    })
  }
  return out
}

/** Tiêu đề văn bản bỏ tên loại ở đầu ("Nghị định quy định …" → "quy định …") vì dòng tên loại đã hiện riêng */
const titleWithoutType = (title: string, typeLabel: string) => {
  const t = title.trim()
  return fold(t).startsWith(fold(typeLabel) + ' ') ? t.slice(typeLabel.length + 1) : t
}

/** "2025-06-25" → "ngày 25 tháng 6 năm 2025" (thể thức văn bản) */
const longDate = (value: string | null) => {
  if (!value) return null
  const [y, m, d] = value.slice(0, 10).split('-').map(Number)
  return y && m && d ? `ngày ${d} tháng ${m} năm ${y}` : null
}

/** id phần tử của một Điều để mục lục và link nhảy tới */
const articleAnchor = (path: string) => `dieu-${path.replace(/^Điều\s+/, '')}`

export {
  articleAnchor,
  findLinks,
  findMatches,
  fold,
  longDate,
  pieces,
  splitLines,
  titleWithoutType,
  type LinkRange,
  type Mark,
  type Piece,
  type ReaderLine,
  type ReaderLink
}
