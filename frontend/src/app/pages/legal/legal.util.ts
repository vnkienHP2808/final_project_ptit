import { isAxiosError } from 'axios'
import type { RoleCode } from '@/shared/types/auth.type'
import type { LegalIngestReport } from '@/shared/types/legal.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import {
  DOCUMENT_TYPE_LABELS,
  INGEST_WARNING_LABELS,
  LEGAL_ERROR_MESSAGES,
  LEGAL_WRITE_ROLES,
  TAX_TYPE_LABELS
} from './legal.constant'

const canWriteLegal = (roles: RoleCode[] | undefined) => !!roles?.some((r) => LEGAL_WRITE_ROLES.includes(r))

const documentTypeLabel = (code: string) => DOCUMENT_TYPE_LABELS[code] ?? code
const taxTypeLabel = (code: string) => TAX_TYPE_LABELS[code] ?? code

/** "2026-01-01" → "01/01/2026"; trống → null */
const formatDay = (value: string | null | undefined) => {
  if (!value) return null
  const [y, m, d] = value.slice(0, 10).split('-')
  return d && m && y ? `${d}/${m}/${y}` : value
}

/** "Hiệu lực 01/07/2025 – 31/12/2026", "Từ 01/07/2025", null khi không có ngày nào */
const validityText = (from: string | null, to: string | null) => {
  const a = formatDay(from)
  const b = formatDay(to)
  if (a && b) return `${a} – ${b}`
  if (a) return `Từ ${a}`
  if (b) return `Đến ${b}`
  return null
}

/** Lỗi của AI có {code, detail}: dùng câu tiếng Việt theo code; lỗi khác dùng câu chung của app */
const legalErrorMessage = (error: unknown) => {
  if (isAxiosError(error)) {
    const code = (error.response?.data as { code?: string } | undefined)?.code
    if (code && LEGAL_ERROR_MESSAGES[code]) return LEGAL_ERROR_MESSAGES[code]
    if (error.response?.status === 409) return LEGAL_ERROR_MESSAGES.invalid_state
    if (error.response?.status === 422) return 'Thông tin chưa hợp lệ, kiểm tra lại các trường đã nhập.'
  }
  return getErrorMessage(error)
}

/** Cảnh báo nạp thành câu; mã chưa biết hiện nguyên */
const ingestWarnings = (report: LegalIngestReport | undefined) =>
  (report?.warnings ?? []).map((w) => {
    const [code, n] = w.split(':')
    const text = INGEST_WARNING_LABELS[code]
    return text ? text.replace('{n}', n ?? '') : w
  })

/** Điều chứa một đường dẫn "Điều 3 > Khoản 2 (phần 1)" → "Điều 3"; phụ lục, biểu mẫu giữ nguyên phần đầu */
const articleOf = (structurePath: string) => structurePath.split(' > ')[0].replace(/\s*\(phần \d+\)$/, '')

export {
  articleOf,
  canWriteLegal,
  documentTypeLabel,
  formatDay,
  ingestWarnings,
  legalErrorMessage,
  taxTypeLabel,
  validityText
}
