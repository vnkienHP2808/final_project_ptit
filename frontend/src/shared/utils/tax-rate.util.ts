import { TREATMENT_LABELS } from '@/shared/constants/tax-rate.constant'
import type { TaxRateValue } from '@/shared/types/tax-alert.type'

const RATE_FORMAT = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 2 })

/** 10 hoặc "10.00" → "10%"; trống → null */
const formatRate = (rate: TaxRateValue | null | undefined) => {
  if (rate === null || rate === undefined || rate === '') return null
  const value = Number(rate)
  return Number.isFinite(value) ? `${RATE_FORMAT.format(value)}%` : null
}

const treatmentLabel = (treatment: string | null | undefined) =>
  treatment ? (TREATMENT_LABELS[treatment] ?? treatment) : null

/** Một mức thuế để hiển thị: "10% · Chịu thuế", "Không chịu thuế", hoặc null khi không có gì */
const rateText = (rate: TaxRateValue | null | undefined, treatment: string | null | undefined) => {
  // "0% · Thuế suất 0%" lặp ý: chỉ giữ cách tính
  if (treatment === 'ZERO_RATED') return treatmentLabel(treatment)
  const parts = [formatRate(rate), treatmentLabel(treatment)].filter(Boolean)
  return parts.length ? parts.join(' · ') : null
}

export { formatRate, rateText, treatmentLabel }
