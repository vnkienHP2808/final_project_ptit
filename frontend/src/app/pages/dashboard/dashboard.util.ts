import dayjs from 'dayjs'
import type { DashboardPeriod } from '@/shared/types/dashboard.type'

const PERIOD_LABELS: Record<DashboardPeriod, string> = {
  TODAY: 'Hôm nay',
  THIS_WEEK: 'Tuần này',
  THIS_MONTH: 'Tháng này',
  THIS_QUARTER: 'Quý này',
  THIS_YEAR: 'Năm nay',
  YESTERDAY: 'Hôm qua',
  LAST_WEEK: 'Tuần trước',
  LAST_MONTH: 'Tháng trước',
  LAST_QUARTER: 'Quý trước',
  LAST_YEAR: 'Năm trước',
  CUSTOM: 'Tùy chọn khoảng ngày'
}

const toOptions = (periods: DashboardPeriod[]) =>
  periods.map((period) => ({ value: period, label: PERIOD_LABELS[period] }))

// Gom nhóm trong ô chọn: kỳ đang chạy / kỳ đã khép lại / tự chọn
const PERIOD_OPTIONS = [
  { label: 'Kỳ hiện tại', options: toOptions(['TODAY', 'THIS_WEEK', 'THIS_MONTH', 'THIS_QUARTER', 'THIS_YEAR']) },
  { label: 'Kỳ trước', options: toOptions(['YESTERDAY', 'LAST_WEEK', 'LAST_MONTH', 'LAST_QUARTER', 'LAST_YEAR']) },
  { label: 'Khác', options: toOptions(['CUSTOM']) }
]

// Ngày backend trả về dạng yyyy-MM-dd, hiển thị ngắn gọn theo vi-VN
const formatDashboardDate = (date: string) => dayjs(date).format('DD/MM/YYYY')

const formatPeriodRange = (fromDate: string, toDate: string) =>
  fromDate === toDate
    ? formatDashboardDate(fromDate)
    : `${formatDashboardDate(fromDate)} – ${formatDashboardDate(toDate)}`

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

// Tiền đồng không có số lẻ; phần lẻ chỉ sinh ra do phân bổ chi phí nhân sự theo ngày
const roundMoney = (value: number) => Math.round(Number(value))

// Tỷ lệ thay đổi so với kỳ trước; null khi kỳ trước bằng 0 (không chia được)
const calcChangeRate = (current: number, previous: number): number | null =>
  previous > 0 ? (current - previous) / previous : null

export {
  PERIOD_LABELS,
  PERIOD_OPTIONS,
  calcChangeRate,
  formatCompactMoney,
  formatDashboardDate,
  formatDecimal,
  formatPercent,
  formatPeriodRange,
  roundMoney
}
