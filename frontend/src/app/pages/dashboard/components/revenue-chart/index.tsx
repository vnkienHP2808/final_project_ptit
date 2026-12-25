import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis
} from 'recharts'
import dayjs from 'dayjs'
import { Card, Money, StateView, formatMoney } from '@/shared/design-system'
import type { RevenueChart } from '@/shared/types/dashboard.type'
import { formatNumber } from '@/shared/utils/number.util'
import type { DashboardResource } from '../../hooks/use-dashboard'
import useChartColors from '../../hooks/use-chart-colors'
import { formatPeriodRange, revenueVatNote } from '../../dashboard.util'
import { BlockError, BlockLoading } from '../block-state'

interface RevenueChartCardProps {
  resource: DashboardResource<RevenueChart>
  onRetry: () => void
}

// Biểu đồ đi theo kỳ đang chọn ở thẻ doanh thu, không còn ô chọn số ngày riêng
const RevenueChartCard = ({ resource, onRetry }: RevenueChartCardProps) => {
  const colors = useChartColors()
  const data = resource.data
  const points = data?.points ?? []
  const isMonthly = data?.granularity === 'MONTH'
  const totalProfit = Number(data?.totalProfit ?? 0)
  const axisTick = { fontSize: 10, fill: colors.axisText }

  return (
    <Card
      className='min-w-0'
      title='Diễn biến doanh thu'
      icon='line-chart'
      actions={
        data ? (
          <span className='text-text-muted text-xs'>
            {formatPeriodRange(data.fromDate, data.toDate)} · theo {isMonthly ? 'tháng' : 'ngày'}
          </span>
        ) : null
      }
    >
      {resource.error ? (
        <BlockError title='Không tải được biểu đồ doanh thu' message={resource.error} onRetry={onRetry} />
      ) : resource.isLoading && !data ? (
        <BlockLoading label='Đang tải biểu đồ doanh thu' lines={6} />
      ) : data ? (
        <div>
          <div className='mb-3 flex flex-wrap gap-2 text-xs'>
            <div className='bg-status-info-bg text-status-info-fg rounded-control px-3 py-1.5'>
              <span>Doanh thu *</span>
              <span className='sb-num ml-1 font-semibold'>{formatMoney(Number(data.totalRevenue))}</span>
            </div>
            <div
              className={`rounded-control px-3 py-1.5 ${totalProfit < 0 ? 'bg-status-danger-bg text-status-danger-fg' : 'bg-status-success-bg text-status-success-fg'}`}
            >
              <span>Lợi nhuận</span>
              <span className='sb-num ml-1 font-semibold'>{formatMoney(totalProfit)}</span>
            </div>
            <div className='bg-surface-subtle text-text-secondary rounded-control px-3 py-1.5'>
              {formatNumber(data.totalOrders)} hóa đơn
            </div>
            <div className='bg-surface-subtle text-text-secondary rounded-control px-3 py-1.5'>{data.days} ngày</div>
          </div>

          {points.length === 1 ? (
            <div className='border-border-subtle bg-surface-subtle rounded-menu border px-4 py-5'>
              <p className='text-text-secondary mb-3 text-xs'>
                {isMonthly
                  ? `Tháng ${dayjs(points[0].date).format('MM/YYYY')}`
                  : dayjs(points[0].date).format('DD/MM/YYYY')}
              </p>
              <dl className='grid grid-cols-1 gap-4 sm:grid-cols-2'>
                <div>
                  <dt className='text-text-muted text-xs'>Doanh thu</dt>
                  <dd className='text-text-strong mt-1 text-xl font-semibold'>
                    <Money value={Number(points[0].revenue)} />
                  </dd>
                </div>
                <div>
                  <dt className='text-text-muted text-xs'>Lợi nhuận</dt>
                  <dd className='mt-1 text-xl font-semibold'>
                    <Money value={Number(points[0].profit)} tone='auto' />
                  </dd>
                </div>
              </dl>
              <p className='text-text-muted mt-4 text-xs'>
                Chỉ có một điểm dữ liệu trong kỳ. Biểu đồ xu hướng sẽ hiển thị khi có từ hai điểm.
              </p>
            </div>
          ) : points.length > 1 ? (
            <ResponsiveContainer width='100%' height={240}>
              <ComposedChart data={points} margin={{ top: 10, right: 12, bottom: 0, left: 0 }}>
                <CartesianGrid strokeDasharray='4 4' vertical={false} stroke={colors.grid} />
                <XAxis
                  dataKey='date'
                  tickLine={false}
                  axisLine={{ stroke: colors.grid }}
                  tick={axisTick}
                  minTickGap={24}
                  tickFormatter={(value) => dayjs(String(value)).format(isMonthly ? 'MM/YYYY' : 'DD/MM')}
                />
                <YAxis
                  tickLine={false}
                  axisLine={false}
                  width={76}
                  tick={axisTick}
                  tickFormatter={(value) => formatMoney(Number(value), { compact: true })}
                />
                {/* Lợi nhuận đã trừ chi phí nhân sự nên có thể âm; vạch 0 giúp dễ nhìn */}
                <ReferenceLine y={0} stroke={colors.reference} />
                <RechartsTooltip
                  cursor={{ stroke: colors.reference, strokeDasharray: '4 4' }}
                  contentStyle={{
                    borderRadius: 8,
                    borderColor: colors.grid,
                    backgroundColor: colors.tooltipBg,
                    color: colors.tooltipText,
                    fontSize: 12
                  }}
                  labelStyle={{ color: colors.tooltipText }}
                  labelFormatter={(label) =>
                    isMonthly
                      ? `Tháng ${dayjs(String(label)).format('MM/YYYY')}`
                      : dayjs(String(label)).format('DD/MM/YYYY')
                  }
                  formatter={(value) => formatMoney(Number(value))}
                />
                <Area
                  type='monotone'
                  dataKey='revenue'
                  name='Doanh thu'
                  stroke={colors.revenue}
                  strokeWidth={2.5}
                  fill={colors.revenue}
                  fillOpacity={0.06}
                  dot={false}
                  activeDot={{ r: 4 }}
                />
                <Line
                  type='monotone'
                  dataKey='profit'
                  name='Lợi nhuận'
                  stroke={colors.profit}
                  strokeWidth={2}
                  strokeDasharray='5 4'
                  dot={false}
                  activeDot={{ r: 4 }}
                />
              </ComposedChart>
            </ResponsiveContainer>
          ) : (
            <StateView compact kind='empty' title='Chưa có điểm dữ liệu để vẽ biểu đồ' />
          )}

          <div className='text-text-muted mt-2 flex flex-wrap items-center gap-4 text-xs'>
            <span className='inline-flex items-center gap-1.5'>
              <span className='size-2 rounded-full' style={{ background: colors.revenue }} />
              Doanh thu
            </span>
            <span className='inline-flex items-center gap-1.5'>
              <span className='size-2 rounded-full' style={{ background: colors.profit }} />
              Lợi nhuận
            </span>
          </div>
          <div className='text-text-muted mt-1 text-xs'>{revenueVatNote(data)}</div>
          <div className='text-text-muted mt-1 text-xs'>
            Lợi nhuận đã trừ giá vốn và chi phí nhân sự phân bổ theo ngày (tháng chưa chốt lương tạm tính theo lương cơ
            bản)
          </div>

          {Number(data.totalRevenue) === 0 && (
            <div className='text-text-muted mt-2 text-xs'>Chưa có hóa đơn hoàn tất trong kỳ này.</div>
          )}
        </div>
      ) : (
        <StateView compact kind='empty' title={resource.isLoading ? 'Đang tải biểu đồ' : 'Chưa có dữ liệu biểu đồ'} />
      )}
    </Card>
  )
}

export type { RevenueChartCardProps }
export default RevenueChartCard
