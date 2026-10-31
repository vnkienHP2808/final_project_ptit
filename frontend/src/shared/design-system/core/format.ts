// Hàm định dạng tách khỏi file component để React Fast Refresh hoạt động

export interface MoneyFormatOptions {
  unit?: string | null
  signed?: boolean
  compact?: boolean
}

/** 1.250.000 đ; số âm dùng dấu trừ thật (−); null/NaN → "—" */
export function formatMoney(
  value: number | null | undefined,
  { unit = 'đ', signed = false, compact = false }: MoneyFormatOptions = {}
) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—'
  const n = Math.round(Number(value))
  const abs = Math.abs(n)
  let body: string
  if (compact && abs >= 1e9) body = (abs / 1e9).toLocaleString('vi-VN', { maximumFractionDigits: 2 }) + ' tỷ'
  else if (compact && abs >= 1e6) body = (abs / 1e6).toLocaleString('vi-VN', { maximumFractionDigits: 1 }) + ' tr'
  else body = abs.toLocaleString('vi-VN')
  const sign = n < 0 ? '−' : signed && n > 0 ? '+' : ''
  return sign + body + (unit ? ' ' + unit : '')
}

export type DateTextMode = 'date' | 'datetime' | 'time' | 'month' | 'relative'

const pad = (n: number) => String(n).padStart(2, '0')

/** DD/MM/YYYY, DD/MM/YYYY HH:mm, Tháng MM/YYYY, "5 phút trước"…; giá trị rỗng hoặc sai → "—" */
export function formatDateText(value: string | Date | null | undefined, mode: DateTextMode = 'date') {
  if (!value) return '—'
  const d = value instanceof Date ? value : new Date(value)
  if (Number.isNaN(d.getTime())) return '—'
  const date = pad(d.getDate()) + '/' + pad(d.getMonth() + 1) + '/' + d.getFullYear()
  const time = pad(d.getHours()) + ':' + pad(d.getMinutes())
  if (mode === 'datetime') return date + ' ' + time
  if (mode === 'time') return time
  if (mode === 'month') return 'Tháng ' + pad(d.getMonth() + 1) + '/' + d.getFullYear()
  if (mode === 'relative') {
    const diff = (Date.now() - d.getTime()) / 1000
    if (diff < 60) return 'Vừa xong'
    if (diff < 3600) return Math.floor(diff / 60) + ' phút trước'
    if (diff < 86400) return Math.floor(diff / 3600) + ' giờ trước'
    if (diff < 172800) return 'Hôm qua, ' + time
    return date
  }
  return date
}
