import { useId, useState, type ReactNode } from 'react'
import dayjs from 'dayjs'
import { DateRangePicker, Money, StatCard, StateView, Tooltip, formatMoney } from '@/shared/design-system'
import type { DateRange } from '@/shared/design-system'
import type { DashboardPeriod, PreviousPeriod, RevenueSummary } from '@/shared/types/dashboard.type'
import { formatNumber } from '@/shared/utils/number.util'
import type { CustomRange, DashboardResource } from '../../hooks/use-dashboard'
import { PERIOD_OPTIONS, calcChangeRate, formatPercent, formatPeriodRange, revenueVatNote } from '../../dashboard.util'
import GroupedSelect from '../_ui/grouped-select'
import { BlockError, BlockLoading } from '../block-state'

const Hint = ({ children }: { children: ReactNode }) => <span className='text-text-muted text-xs'>{children}</span>

// So sánh với kỳ trước: tăng = xanh, giảm = đỏ (StatCard tô màu theo trend); di chuột để xem số của kỳ trước
interface Compare {
  delta?: ReactNode
  trend?: 'up' | 'down'
  note?: string
}

const NO_PREVIOUS: Compare = { note: 'Chưa có số liệu kỳ trước' }

const previousRangeLabel = (previous: PreviousPeriod) => formatPeriodRange(previous.fromDate, previous.toDate)

const withPreviousTooltip = (text: string, tooltip: string) => (
  <Tooltip content={tooltip}>
    <span className='cursor-help'>{text}</span>
  </Tooltip>
)

const revenueCompare = (data: RevenueSummary): Compare => {
  const previous = data.previous
  if (!previous) return {}
  const rate = calcChangeRate(Number(data.revenue), Number(previous.revenue))
  if (rate === null) return NO_PREVIOUS

  return {
    trend: rate >= 0 ? 'up' : 'down',
    delta: withPreviousTooltip(
      `${formatPercent(Math.abs(rate))} so với kỳ trước`,
      `Kỳ trước (${previousRangeLabel(previous)}): ${formatMoney(Number(previous.revenue))}`
    )
  }
}

// Lợi nhuận có thể âm nên so sánh bằng số tiền chênh lệch, không dùng phần trăm
const profitCompare = (data: RevenueSummary): Compare => {
  const previous = data.previous
  if (!previous) return {}
  // Kỳ trước không có hóa đơn thì chênh lệch lợi nhuận chỉ phản ánh chi phí nhân sự,
  // không đủ ý nghĩa để so sánh — hiển thị như kỳ chưa có số liệu.
  if (Number(previous.orderCount) === 0 && Number(previous.revenue) === 0) return NO_PREVIOUS
  const delta = Number(data.profit) - Number(previous.profit)

  return {
    trend: delta >= 0 ? 'up' : 'down',
    delta: withPreviousTooltip(
      `${delta >= 0 ? '+' : '−'}${formatMoney(Math.abs(delta))} so với kỳ trước`,
      `Kỳ trước (${previousRangeLabel(previous)}): ${formatMoney(Number(previous.profit))}`
    )
  }
}

const statFooter = (hint: string, compare: Compare = {}) => (
  <div className='flex flex-col gap-0.5'>
    <Hint>{hint}</Hint>
    {compare.note && <Hint>{compare.note}</Hint>}
  </div>
)

interface RevenueSummaryProps {
  resource: DashboardResource<RevenueSummary>
  period: DashboardPeriod
  customRange: CustomRange | null
  onPeriodChange: (period: DashboardPeriod) => void
  onCustomRangeChange: (range: CustomRange) => void
  onRetry: () => void
}

const EMPTY_RANGE: DateRange = [null, null]

const RevenueSummaryCard = ({
  resource,
  period,
  customRange,
  onPeriodChange,
  onCustomRangeChange,
  onRetry
}: RevenueSummaryProps) => {
  const headingId = useId()
  const data = resource.data
  const margin = data && data.revenue > 0 ? data.profit / data.revenue : 0
  const profitIsNegative = data ? Number(data.profit) < 0 : false
  const revenueChange = data ? revenueCompare(data) : {}
  const profitChange = data ? profitCompare(data) : {}

  // Ô ngày gõ sai, sau hôm nay hoặc bị xóa trống thì hiện lại khoảng đang xem (như RangePicker cũ không cho xóa),
  // câu lỗi giữ lại dưới ô để người dùng biết vì sao chữ vừa gõ không được nhận
  const [rangeError, setRangeError] = useState<string | null>(null)
  const [rangeResetKey, setRangeResetKey] = useState(0)

  const handleRangeChange = ([from, to]: DateRange) => {
    if (from && to) {
      setRangeError(null)
      onCustomRangeChange([from, to])
      return
    }
    setRangeResetKey((key) => key + 1)
  }

  return (
    <section className='flex min-w-0 flex-col gap-3' aria-labelledby={headingId}>
      <div className='flex flex-wrap items-center justify-between gap-3'>
        <h2 id={headingId} className='text-text-strong text-lg font-semibold'>
          Doanh thu & lợi nhuận
        </h2>
        <GroupedSelect
          size='sm'
          value={period}
          groups={PERIOD_OPTIONS}
          onChange={onPeriodChange}
          className='w-[190px]'
          aria-label='Chọn kỳ thống kê doanh thu'
        />
      </div>
      {period === 'CUSTOM' && (
        <div className='mb-3 w-full sm:w-[300px]'>
          <DateRangePicker
            value={customRange ?? EMPTY_RANGE}
            maxDate={dayjs()}
            error={rangeError !== null}
            resetKey={rangeResetKey}
            onChange={handleRangeChange}
            // Lần reset gọi lại với null: bỏ qua để câu lỗi vừa báo không bị xóa
            onInvalidChange={(message) => {
              if (message) setRangeError(message)
            }}
          />
          {rangeError && (
            <div className='text-status-danger-fg mt-1 text-xs' role='alert'>
              {rangeError}
            </div>
          )}
          <div className='text-text-muted mt-1 text-[11px]'>Tối đa 366 ngày.</div>
        </div>
      )}

      {resource.error ? (
        <BlockError title='Không tải được doanh thu' message={resource.error} onRetry={onRetry} />
      ) : resource.isLoading && !data ? (
        <BlockLoading label='Đang tải doanh thu' lines={3} />
      ) : data ? (
        <div>
          <div className='text-text-secondary mb-3 text-xs font-medium'>
            {formatPeriodRange(data.fromDate, data.toDate)}
          </div>

          <div className='app-dashboard-stats'>
            <StatCard
              label='Doanh thu *'
              icon='arrow-up'
              value={<Money value={Number(data.revenue)} compact />}
              delta={revenueChange.delta}
              trend={revenueChange.trend}
              footer={statFooter(`${formatNumber(Number(data.orderCount))} đơn hoàn tất`, revenueChange)}
            />
            <StatCard
              label='Lợi nhuận'
              icon='rise'
              value={<Money value={Number(data.profit)} compact tone={profitIsNegative ? 'negative' : 'positive'} />}
              delta={profitChange.delta}
              trend={profitChange.trend}
              footer={statFooter(`Biên lợi nhuận ${formatPercent(margin)}`, profitChange)}
            />
            <StatCard
              label='Giá vốn hàng bán'
              icon='shopping-cart'
              value={<Money value={Number(data.cogs)} compact />}
              footer={statFooter(`Tính ${formatNumber(Number(data.orderCount))} hóa đơn hoàn tất`)}
            />
            <StatCard
              label='Chi phí nhân sự'
              icon='team'
              value={<Money value={Number(data.staffCost)} compact />}
              footer={statFooter('Theo số ngày trong kỳ')}
            />
          </div>

          <p className='text-text-muted mt-3 text-xs leading-relaxed'>
            {revenueVatNote(data)}
            <br />
            Lợi nhuận = doanh thu − giá vốn − chi phí nhân sự. Tháng chưa chốt lương sẽ được tạm tính theo lương cơ bản.
          </p>
        </div>
      ) : (
        <StateView
          compact
          kind='empty'
          title={period === 'CUSTOM' ? 'Chọn khoảng ngày cần xem' : 'Chưa có dữ liệu doanh thu'}
        />
      )}
    </section>
  )
}

export type { RevenueSummaryProps }
export default RevenueSummaryCard
