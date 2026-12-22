import dayjs from 'dayjs'
import type { DashboardPeriod, RevenueChart, RevenueSummary } from '@/shared/types/dashboard.type'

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

// Gom nhóm trong ô chọn (optgroup): kỳ đang chạy / kỳ đã khép lại / tự chọn
const PERIOD_OPTIONS: { label: string; options: { value: DashboardPeriod; label: string }[] }[] = [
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

const formatPercent = (value: number) => `${formatDecimal(value * 100, 1)}%`

// Tỷ lệ thay đổi so với kỳ trước; null khi kỳ trước bằng 0 (không chia được)
const calcChangeRate = (current: number, previous: number): number | null =>
  previous > 0 ? (current - previous) / previous : null

// Ghi chú dấu * cạnh "Doanh thu": doanh thu có gồm thuế GTGT không, theo phương pháp kê khai GTGT của công ty.
// Khấu trừ: chưa gồm VAT (tiền thuế trên hóa đơn là khoản thu hộ phải nộp lại); trực tiếp trên doanh thu: đã gồm VAT.
const revenueVatNote = (data: Pick<RevenueSummary | RevenueChart, 'revenueIncludesVat' | 'vatMethod'>): string => {
  if (data.revenueIncludesVat)
    return '* Doanh thu đã gồm thuế GTGT (kê khai theo phương pháp trực tiếp trên doanh thu).'
  if (data.vatMethod === 'DEDUCTION')
    return '* Doanh thu chưa gồm thuế GTGT (kê khai theo phương pháp khấu trừ, tiền thuế trên hóa đơn là khoản phải nộp lại).'
  return '* Doanh thu chưa gồm thuế GTGT. Hồ sơ thuế chưa chọn phương pháp tính thuế GTGT, cập nhật ở trang Thông tin doanh nghiệp.'
}

export {
  PERIOD_LABELS,
  PERIOD_OPTIONS,
  calcChangeRate,
  formatDashboardDate,
  formatDecimal,
  formatPercent,
  formatPeriodRange,
  revenueVatNote
}
