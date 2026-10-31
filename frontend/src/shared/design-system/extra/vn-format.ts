import dayjs, { type Dayjs } from 'dayjs'
import customParseFormat from 'dayjs/plugin/customParseFormat'

dayjs.extend(customParseFormat)

export const VN_DATE_FORMAT = 'DD/MM/YYYY'
export const VN_MONTH_FORMAT = 'MM/YYYY'

export interface VnNumberOptions {
  /** Số chữ số thập phân tối đa; 0 (mặc định) = chỉ nhận số nguyên */
  decimals?: number
}

/**
 * Đọc số kiểu Việt Nam: dấu chấm nhóm nghìn, dấu phẩy thập phân, nhận cả "-" và "−".
 * Chuỗi rỗng, sai nhóm nghìn ("1.2"), thừa chữ số thập phân hoặc ký tự lạ → null, không ném lỗi.
 */
export function parseVnNumber(text: string, { decimals = 0 }: VnNumberOptions = {}): number | null {
  const t = text.trim().replace(/−/g, '-')
  const m = /^(-?)(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d+))?$/.exec(t)
  if (!m) return null
  const [, sign, intPart, frac] = m
  if (frac !== undefined && frac.length > decimals) return null
  const n = Number(intPart.replace(/\./g, '') + (frac ? '.' + frac : ''))
  if (!Number.isFinite(n)) return null
  return sign ? -n : n
}

/** 1.250.000 · 12,5 · −300; null/NaN → '' */
export function formatVnNumber(n: number | null | undefined, { decimals = 0 }: VnNumberOptions = {}): string {
  if (n === null || n === undefined || !Number.isFinite(n)) return ''
  const body = Math.abs(n).toLocaleString('vi-VN', { maximumFractionDigits: decimals, useGrouping: true })
  return (n < 0 ? '−' : '') + body
}

/** Chỉ nhận đúng DD/MM/YYYY và ngày có thật (31/02 → null) */
export function parseVnDate(text: string): Dayjs | null {
  const t = text.trim()
  if (!t) return null
  const d = dayjs(t, VN_DATE_FORMAT, true)
  return d.isValid() && d.format(VN_DATE_FORMAT) === t ? d : null
}

export function formatVnDate(d: Dayjs | null | undefined): string {
  return d && d.isValid() ? d.format(VN_DATE_FORMAT) : ''
}

/** Chỉ nhận đúng MM/YYYY; trả ngày đầu tháng */
export function parseVnMonth(text: string): Dayjs | null {
  const t = text.trim()
  if (!/^\d{2}\/\d{4}$/.test(t)) return null
  const d = dayjs(t, VN_MONTH_FORMAT, true)
  return d.isValid() && d.format(VN_MONTH_FORMAT) === t ? d.startOf('month') : null
}

export function formatVnMonth(d: Dayjs | null | undefined): string {
  return d && d.isValid() ? d.format(VN_MONTH_FORMAT) : ''
}
