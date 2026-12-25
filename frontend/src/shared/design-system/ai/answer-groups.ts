import type { ReactNode } from 'react'

/**
 * Gom các phần phụ của câu trả lời AI để hiện gọn (spec 2026-11-16-ai-answer-compact):
 * - lưu ý và mục cần bổ sung theo tiền tố loại thuế ("Thuế GTGT: …");
 * - nguồn trích dẫn theo văn bản.
 * Chữ do code AI viết nên tiền tố ổn định. Dòng không có tiền tố vẫn hiện như cũ.
 */

/** "Thuế" + tên viết tắt in hoa + ":" ở đầu dòng. "Thuế suất:" không khớp vì chữ thường. */
const TOPIC = /^\s*(Thuế\s+[A-ZĐ]{2,6})\s*:\s*/
const ITEM = /^\s*-\s+/

export interface TopicGroup {
  topic: string | null
  items: string[]
}

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

/** Gom dòng theo loại thuế, giữ thứ tự xuất hiện đầu tiên. Không dòng nào có tiền tố thì trả về một nhóm null. */
export function groupByTopic(lines: string[]): TopicGroup[] {
  const groups = new Map<string | null, string[]>()
  for (const line of lines) {
    const m = TOPIC.exec(line)
    const topic = m ? m[1].replace(/\s+/g, ' ') : null
    const text = m ? cap(line.slice(m[0].length).trim()) : line
    groups.set(topic, [...(groups.get(topic) ?? []), text])
  }
  return [...groups].map(([topic, items]) => ({ topic, items }))
}

/** "Thuế GTGT" → "GTGT" */
export const topicShort = (topic: string) => topic.replace(/^Thuế\s+/, '')

/** "Câu dẫn:\n- mục 1;\n- mục 2." → câu dẫn và các mục (bỏ ";" hoặc "." cuối). Không có dạng danh sách thì null. */
export function splitClarification(text: string): { lead: string; items: string[] } | null {
  const lines = text.split('\n').filter((l) => l.trim())
  const items = lines
    .filter((l) => ITEM.test(l))
    .map((l) =>
      l
        .replace(ITEM, '')
        .replace(/[;.]\s*$/, '')
        .trim()
    )
  if (!items.length) return null
  return {
    lead: lines
      .filter((l) => !ITEM.test(l))
      .join(' ')
      .trim(),
    items
  }
}

/** Dòng đầu của mẫu "Điền vào ô chat"; khi gửi, dòng mẫu chưa điền bị bỏ (stripEmptyFill) */
export const FILL_LEAD = 'Bổ sung số liệu:'

/**
 * Mẫu để người dùng điền số: mỗi mục có tiền tố loại thuế một dòng "- Thuế X: tên khoản: ".
 * Bỏ ví dụ trong ngoặc và đuôi nói mục đích (", để chọn đúng thuế suất"). Mục không có tiền tố (ví dụ chọn loại
 * hình doanh nghiệp) không phải số để điền.
 */
export function buildFillTemplate(text: string): string | null {
  const parts = splitClarification(text)
  const lines = (parts?.items ?? []).flatMap((item) => {
    const m = TOPIC.exec(item)
    if (!m) return []
    const name = item
      .slice(m[0].length)
      .replace(/\s*\([^)]*\)/g, '')
      .replace(/,\s*để\s.*$/, '')
      .trim()
    return [`- ${m[1]}: ${name}: `]
  })
  return lines.length ? [FILL_LEAD, ...lines].join('\n') : null
}

/** Tin gửi từ mẫu: bỏ các dòng "- …:" chưa điền. Không còn gì để gửi thì trả về ''. Chuỗi khác giữ nguyên. */
export function stripEmptyFill(text: string): string {
  if (!text.startsWith(FILL_LEAD)) return text
  const kept = text
    .split('\n')
    .slice(1)
    .map((l) => l.trimEnd())
    .filter((l) => l.trim() && !(ITEM.test(l) && l.endsWith(':')))
  return kept.length ? [FILL_LEAD, ...kept].join('\n') : ''
}

export interface DocumentGroup<T> {
  document: string
  items: T[]
}

/** Gom nguồn cùng văn bản. Văn bản xếp theo số nguồn nhỏ nhất; nguồn trong một văn bản xếp theo số. */
export function groupByDocument<T extends { n?: number; document: ReactNode }>(items: T[]): DocumentGroup<T>[] {
  const num = (x: T) => x.n ?? Number.POSITIVE_INFINITY
  const groups = new Map<string, T[]>()
  for (const item of items) {
    const key = String(item.document)
    groups.set(key, [...(groups.get(key) ?? []), item])
  }
  return [...groups]
    .map(([document, list]) => ({ document, items: [...list].sort((a, b) => num(a) - num(b)) }))
    .sort((a, b) => num(a.items[0]) - num(b.items[0]))
}
