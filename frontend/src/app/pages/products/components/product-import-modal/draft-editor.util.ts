import { formatVnNumber } from '@/shared/design-system'
import type { ProductDraft, ProductImportPreview } from '@/shared/types/product.type'

// một sản phẩm trong bảng sửa (file AI đọc): bản nháp và lỗi của lần kiểm tra gần nhất (null: hợp lệ)
export interface EditableDraft {
  key: string
  draft: ProductDraft
  error: string | null
}

const firstRow = (draft: ProductDraft) => draft.variants[0]?.rowNumber ?? Number.MAX_SAFE_INTEGER

// sản phẩm hợp lệ và sản phẩm lỗi còn bản nháp gộp thành một danh sách theo thứ tự dòng; lỗi không có bản nháp (vd cùng
// tên khác đơn vị tính) vẫn hiện ở bảng lỗi
export const toEditable = (preview: ProductImportPreview): EditableDraft[] =>
  [
    ...preview.products.map((draft) => ({ draft, error: null as string | null })),
    ...preview.errorRows.flatMap((row) => (row.draft ? [{ draft: row.draft, error: row.message }] : []))
  ]
    .sort((a, b) => firstRow(a.draft) - firstRow(b.draft))
    .map((item, index) => ({ ...item, key: String(index) }))

// Java báo đủ lỗi của một sản phẩm trong một câu, cách nhau "; "; lỗi của một biến thể mở đầu bằng "Dòng N: ". Bảng sửa
// có một dòng mỗi biến thể: lỗi "Dòng N:" hiện ở dòng N, lỗi của cả sản phẩm (và lỗi không thuộc dòng nào của sản phẩm)
// hiện ở dòng đầu, để câu lỗi không lặp ở mọi dòng. rowNumbers: số dòng các biến thể của sản phẩm, theo thứ tự.
export const rowError = (error: string, rowNumbers: (number | null)[], index: number): string | null => {
  const owner = (part: string) => {
    const found = /^Dòng (\d+): /.exec(part)
    const at = found ? rowNumbers.indexOf(Number(found[1])) : -1
    return at >= 0 ? at : 0
  }
  const parts = error.split('; ').filter((part) => owner(part) === index)
  return parts.length > 0 ? parts.join('; ') : null
}

// Giá trong bảng sửa đọc như Java (ImportFileUtil.parseAmount, spec §5.2): "28.000", "1.200.000đ", "28,000" là hàng
// nghìn; "2,55" và "2.55" là số lẻ; có cả hai dấu ("12.500,5") thì dấu sau cùng là dấu thập phân. Chặt hơn Java một
// chút: Java còn nhận "-" (là 0), ".5", "+5", "5e3", ở đây các chữ đó không đọc được để người dùng gõ lại cho rõ; số
// đã đọc được thì luôn giống Java. Không đọc được (vd "abc") thì null: ô báo đỏ, Java báo thiếu giá khi kiểm lại.
const DOT_THOUSANDS = /^-?[1-9]\d{0,2}(\.\d{3})+$/
const COMMA_THOUSANDS = /^-?[1-9]\d{0,2}(,\d{3})+$/
// đang gõ dở một số hàng nghìn: "1.200." rồi "1.200.0", "1.200.00" trước khi thành "1.200.000"
const THOUSANDS_IN_PROGRESS = /^-?[1-9]\d{0,2}([.,]\d{3})*[.,]\d{0,2}$/

// bỏ đơn vị tiền, dấu cách; dấu trừ "−" (formatVnNumber dùng khi hiện số âm) và "–" thành "-"
const normalize = (text: string) =>
  text
    .toLowerCase()
    .replace(/vnđ|vnd|đồng|dong|đ|₫/g, '')
    .replace(/[\s\u00a0]/g, '')
    .replace(/[\u2212\u2013]/g, '-')

export const parsePrice = (text: string): number | null => {
  let s = normalize(text)
  if (DOT_THOUSANDS.test(s)) s = s.replace(/\./g, '')
  else if (COMMA_THOUSANDS.test(s)) s = s.replace(/,/g, '')
  else if (s.includes('.') && s.includes(','))
    s = s.lastIndexOf(',') > s.lastIndexOf('.') ? s.replace(/\./g, '').replace(',', '.') : s.replace(/,/g, '')
  else s = s.replace(/,/g, '.')
  // "2." khi đang gõ dở vẫn đọc là 2
  return /^-?\d+(\.\d*)?$/.test(s) ? Number(s) : null
}

/** Chữ chưa đọc được nhưng đang gõ dở một số hàng nghìn ("1.200."): ô chưa báo đỏ khi đang gõ, rời ô mới báo */
export const isPriceInProgress = (text: string): boolean =>
  parsePrice(text) === null && THOUSANDS_IN_PROGRESS.test(normalize(text))

/** 28000 → "28.000", 2.55 → "2,55", -5000 → "−5.000"; parsePrice đọc lại ra đúng số đó */
export const formatPrice = (value: number | null): string =>
  value == null ? '' : formatVnNumber(value, { decimals: 2 })
