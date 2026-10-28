import dayjs from 'dayjs'
import type { DashboardPeriod } from '@/shared/types/dashboard.type'

const PERIOD_LABELS: Record<DashboardPeriod, string> = {
  TODAY: 'Hôm nay',
  THIS_WEEK: 'Tuần này',
  THIS_MONTH: 'Tháng này',
  THIS_QUARTER: 'Quý này',
  THIS_YEAR: 'Năm nay'
}

const PERIOD_OPTIONS = (Object.keys(PERIOD_LABELS) as DashboardPeriod[]).map((period) => ({
  value: period,
  label: PERIOD_LABELS[period]
}))

// Ngày backend trả về dạng yyyy-MM-dd, hiển thị ngắn gọn theo vi-VN
const formatDashboardDate = (date: string) => dayjs(date).format('DD/MM/YYYY')

const formatPeriodRange = (fromDate: string, toDate: string) =>
  `${formatDashboardDate(fromDate)} – ${formatDashboardDate(toDate)}`

const formatDecimal = (value: number, digits: number) =>
  value.toLocaleString('vi-VN', { maximumFractionDigits: digits })

// Nhãn trục biểu đồ cần ngắn; số tiền đầy đủ vẫn dùng formatCurrency khi hiện tooltip
const formatCompactMoney = (value: number) => {
  const absolute = Math.abs(value)
  if (absolute >= 1_000_000_000) return `${formatDecimal(value / 1_000_000_000, 1)} tỷ`
  if (absolute >= 1_000_000) return `${formatDecimal(value / 1_000_000, 1)} tr`
  if (absolute >= 1_000) return `${formatDecimal(value / 1_000, 0)} k`
  return formatDecimal(value, 0)
}

const formatPercent = (value: number) => `${formatDecimal(value * 100, 1)}%`

export {
  PERIOD_LABELS,
  PERIOD_OPTIONS,
  formatCompactMoney,
  formatDashboardDate,
  formatDecimal,
  formatPercent,
  formatPeriodRange
}
