import { Alert, Button, Card, Empty, Flex, Select, Skeleton } from 'antd'
import { LineChartOutlined } from '@ant-design/icons'
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis
} from 'recharts'
import dayjs from 'dayjs'
import type { RevenueChart } from '@/shared/types/dashboard.type'
import { formatCurrency, formatNumber } from '@/shared/utils/number.util'
import type { DashboardResource } from '../../hooks/use-dashboard'
import { formatCompactMoney } from '../../dashboard.util'

const DAY_OPTIONS = Array.from({ length: 31 }, (_, index) => ({
  value: index + 1,
  label: `${index + 1} ngày`
}))

interface RevenueChartCardProps {
  resource: DashboardResource<RevenueChart>
  days: number
  onDaysChange: (days: number) => void
  onRetry: () => void
}

const RevenueChartCard = ({ resource, days, onDaysChange, onRetry }: RevenueChartCardProps) => {
  const data = resource.data
  const points = data?.points ?? []
  const totalRevenue = points.reduce((sum, point) => sum + Number(point.revenue), 0)
  const totalProfit = points.reduce((sum, point) => sum + Number(point.profit), 0)
  const totalOrders = points.reduce((sum, point) => sum + Number(point.orderCount), 0)

  return (
    <Card
      className='!rounded-2xl !border-slate-200/80 !shadow-sm'
      title={
        <Flex align='center' gap={10}>
          <span className='flex size-8 items-center justify-center rounded-lg bg-cyan-50 text-cyan-600'>
            <LineChartOutlined />
          </span>
          <span>Diễn biến doanh thu</span>
        </Flex>
      }
      extra={
        <Select
          size='small'
          value={days}
          options={DAY_OPTIONS}
          onChange={onDaysChange}
          className='w-[110px]'
          aria-label='Chọn số ngày xem biểu đồ'
        />
      }
    >
      {resource.error ? (
        <Alert
          type='error'
          showIcon
          message='Không tải được biểu đồ doanh thu'
          description={resource.error}
          action={
            <Button size='small' onClick={onRetry}>
              Thử lại
            </Button>
          }
        />
      ) : resource.isLoading && !data ? (
        <Skeleton active paragraph={{ rows: 6 }} />
      ) : data ? (
        <div>
          <div className='mb-3 flex flex-wrap gap-2 text-xs'>
            <div className='rounded-lg bg-blue-50 px-3 py-1.5 text-blue-700'>
              <span className='text-blue-500'>Doanh thu</span>
              <span className='ml-1 font-semibold'>{formatCurrency(totalRevenue)}</span>
            </div>
            <div className='rounded-lg bg-emerald-50 px-3 py-1.5 text-emerald-700'>
              <span className='text-emerald-500'>Lợi nhuận</span>
              <span className='ml-1 font-semibold'>{formatCurrency(totalProfit)}</span>
            </div>
            <div className='rounded-lg bg-slate-100 px-3 py-1.5 text-slate-600'>
              {formatNumber(totalOrders)} hóa đơn
            </div>
            <div className='rounded-lg bg-slate-100 px-3 py-1.5 text-slate-600'>{data.days} ngày gần nhất</div>
          </div>

          {points.length > 0 ? (
            <ResponsiveContainer width='100%' height={300}>
              <ComposedChart data={points} margin={{ top: 10, right: 12, bottom: 0, left: 0 }}>
                <defs>
                  <linearGradient id='dashboardRevenueFill' x1='0' y1='0' x2='0' y2='1'>
                    <stop offset='0%' stopColor='#3b82f6' stopOpacity={0.24} />
                    <stop offset='100%' stopColor='#3b82f6' stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray='4 4' vertical={false} stroke='#e2e8f0' />
                <XAxis
                  dataKey='date'
                  tickLine={false}
                  axisLine={{ stroke: '#cbd5e1' }}
                  tick={{ fontSize: 10, fill: '#94a3b8' }}
                  minTickGap={24}
                  tickFormatter={(value) => dayjs(String(value)).format('DD/MM')}
                />
                <YAxis
                  tickLine={false}
                  axisLine={false}
                  width={64}
                  tick={{ fontSize: 10, fill: '#94a3b8' }}
                  tickFormatter={(value) => formatCompactMoney(Number(value))}
                />
                <RechartsTooltip
                  cursor={{ stroke: '#94a3b8', strokeDasharray: '4 4' }}
                  contentStyle={{ borderRadius: 12, borderColor: '#e2e8f0', fontSize: 12 }}
                  labelFormatter={(label) => dayjs(String(label)).format('DD/MM/YYYY')}
                  formatter={(value) => formatCurrency(Number(value))}
                />
                <Area
                  type='monotone'
                  dataKey='revenue'
                  name='Doanh thu'
                  stroke='#2563eb'
                  strokeWidth={2.5}
                  fill='url(#dashboardRevenueFill)'
                  dot={false}
                  activeDot={{ r: 4 }}
                />
                <Line
                  type='monotone'
                  dataKey='profit'
                  name='Lợi nhuận'
                  stroke='#10b981'
                  strokeWidth={2}
                  strokeDasharray='5 4'
                  dot={false}
                  activeDot={{ r: 4 }}
                />
              </ComposedChart>
            </ResponsiveContainer>
          ) : (
            <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description='Chưa có điểm dữ liệu để vẽ biểu đồ' />
          )}

          <Flex align='center' gap={16} wrap='wrap' className='mt-2 text-xs text-slate-500'>
            <span className='inline-flex items-center gap-1.5'>
              <span className='size-2 rounded-full bg-blue-500' />
              Doanh thu
            </span>
            <span className='inline-flex items-center gap-1.5'>
              <span className='size-2 rounded-full bg-emerald-500' />
              Lợi nhuận
            </span>
          </Flex>

          {totalRevenue === 0 && (
            <div className='mt-2 text-xs text-slate-400'>Chưa có hóa đơn hoàn tất trong {data.days} ngày gần nhất.</div>
          )}
        </div>
      ) : (
        <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description='Chưa có dữ liệu biểu đồ' />
      )}
    </Card>
  )
}

export type { RevenueChartCardProps }
export default RevenueChartCard
