import { isAxiosError } from 'axios'
import { describeAiError } from '@/shared/services/ai-errors'
import type { AiJob, TaxAlert, TaxLegalBasis, TaxScanResult } from '@/shared/types/tax-alert.type'
import {
  RULE_LABELS,
  SCAN_ERROR_MESSAGES,
  SCAN_GENERIC_ERROR,
  TAX_ALERT_ERROR_MESSAGES,
  TAX_ALERT_INVALID_INPUT
} from './tax-alert.constant'

const productLabel = (alert: Pick<TaxAlert, 'product_name' | 'product_id'>) =>
  alert.product_name || `Sản phẩm #${alert.product_id}`

const ruleLabel = (code: string | null | undefined) => (code ? (RULE_LABELS[code] ?? code) : null)

/** "69/2025/TT-BTC — Điều 5 > Khoản 2"; thiếu cả hai thì dùng nhãn nguồn */
const basisTitle = (basis: TaxLegalBasis) =>
  [basis.document_number, basis.structure_path].filter(Boolean).join(' — ') || basis.label || 'Văn bản luật'

/**
 * Lỗi khi trả lời cảnh báo: mã riêng của Luồng 2 trước, rồi 409 (cảnh báo không còn mở), 422 chung;
 * mã chung của AI/proxy (role_forbidden, ai_unavailable…) dùng câu của ai-errors.
 */
const taxAlertErrorMessage = (error: unknown) => {
  if (isAxiosError(error)) {
    const status = error.response?.status
    const code = (error.response?.data as { code?: unknown } | undefined)?.code
    if (typeof code === 'string' && TAX_ALERT_ERROR_MESSAGES[code]) return TAX_ALERT_ERROR_MESSAGES[code]
    if (status === 409) return TAX_ALERT_ERROR_MESSAGES.conflict
    if (status === 422 && (!code || code === 'invalid_input')) return TAX_ALERT_INVALID_INPUT
  }
  return describeAiError(error).message
}

const isConflict = (error: unknown) => isAxiosError(error) && error.response?.status === 409

/** Job quét bị lỗi: câu theo mã lỗi đầu tiên */
const scanErrorMessage = (job: AiJob<TaxScanResult>) => {
  const code = job.errors[0]?.code
  return (code && SCAN_ERROR_MESSAGES[code]) || SCAN_GENERIC_ERROR
}

export { basisTitle, isConflict, productLabel, ruleLabel, scanErrorMessage, taxAlertErrorMessage }
