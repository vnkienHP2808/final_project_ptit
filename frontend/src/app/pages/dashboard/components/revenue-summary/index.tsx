import { Alert, Button, Card, DatePicker, Empty, Flex, Select, Skeleton, Tooltip } from 'antd'
import type { ReactNode } from 'react'
import dayjs from 'dayjs'
import {
  ArrowUpOutlined,
  CaretDownOutlined,
  CaretUpOutlined,
  DollarOutlined,
  RiseOutlined,
  ShoppingCartOutlined,
  TeamOutlined
} from '@ant-design/icons'
import type { DashboardPeriod, PreviousPeriod, RevenueSummary } from '@/shared/types/dashboard.type'
import { formatCurrency, formatNumber } from '@/shared/utils/number.util'
import type { CustomRange, DashboardResource } from '../../hooks/use-dashboard'
import { PERIOD_OPTIONS, calcChangeRate, formatPercent, formatPeriodRange, roundMoney } from '../../dashboard.util'

const money = (value: number) => formatCurrency(roundMoney(value))

interface KpiTileProps {
  label: string
  value: string
  icon: ReactNode
  iconClass: string
  valueClass?: string
  hint?: string
  compare?: ReactNode
}

const KpiTile = ({ label, value, icon, iconClass, valueClass = 'text-slate-800', hint, compare }: KpiTileProps) => (
  <div className='rounded-xl border border-slate-200/80 bg-white p-3.5'>
    <div className='flex items-center gap-2 text-xs font-medium text-slate-500'>
      <span className={`flex size-7 items-center justify-center rounded-lg ${iconClass}`}>{icon}</span>
      {label}
    </div>
    <div className={`mt-2 text-lg font-semibold ${valueClass}`}>{value}</div>
    {hint && <div className='mt-0.5 text-xs text-slate-400'>{hint}</div>}
    {compare}
  </div>
)

interface ChangeIndicatorProps {
  isUp: boolean
  text: string
  tooltip: string
}

// Tăng = xanh, giảm = đỏ; di chuột để xem số của kỳ trước
const ChangeIndicator = ({ isUp, text, tooltip }: ChangeIndicatorProps) => (
  <Tooltip title={tooltip}>
    <span
      className={`mt-1 inline-flex items-center gap-0.5 text-xs font-medium ${isUp ? 'text-emerald-600' : 'text-rose-600'}`}
    >
      {isUp ? <CaretUpOutlined /> : <CaretDownOutlined />}
      {text}
    </span>
  </Tooltip>
)

const NoPreviousData = () => <div className='mt-1 text-xs text-slate-400'>Chưa có số liệu kỳ trước</div>

const previousRangeLabel = (previous: PreviousPeriod) => formatPeriodRange(previous.fromDate, previous.toDate)

const renderRevenueCompare = (data: RevenueSummary) => {
  const previous = data.previous
  if (!previous) return null
  const rate = calcChangeRate(Number(data.revenue), Number(previous.revenue))
  if (rate === null) return <NoPreviousData />

  return (
    <ChangeIndicator
      isUp={rate >= 0}
      text={`${formatPercent(Math.abs(rate))} so với kỳ trước`}
      tooltip={`Kỳ trước (${previousRangeLabel(previous)}): ${money(Number(previous.revenue))}`}
    />
  )
}

// Lợi nhuận có thể âm nên so sánh bằng số tiền chênh lệch, không dùng phần trăm
const renderProfitCompare = (data: RevenueSummary) => {
  const previous = data.previous
  if (!previous) return null
  // Kỳ trước không có hóa đơn thì chênh lệch lợi nhuận chỉ phản ánh chi phí nhân sự,
  // không đủ ý nghĩa để so sánh — hiển thị như kỳ chưa có số liệu.
  if (Number(previous.orderCount) === 0 && Number(previous.revenue) === 0) return <NoPreviousData />
  const delta = Number(data.profit) - Number(previous.profit)

  return (
    <ChangeIndicator
      isUp={delta >= 0}
      text={`${delta >= 0 ? '+' : '−'}${money(Math.abs(delta))} so với kỳ trước`}
      tooltip={`Kỳ trước (${previousRangeLabel(previous)}): ${money(Number(previous.profit))}`}
    />
  )
}

interface RevenueSummaryProps {
  resource: DashboardResource<RevenueSummary>
  period: DashboardPeriod
  customRange: CustomRange | null
  onPeriodChange: (period: DashboardPeriod) => void
  onCustomRangeChange: (range: CustomRange) => void
  onRetry: () => void
}

const RevenueSummaryCard = ({
  resource,
  period,
  customRange,
  onPeriodChange,
  onCustomRangeChange,
  onRetry
}: RevenueSummaryProps) => {
  const data = resource.data
  const margin = data && data.revenue > 0 ? data.profit / data.revenue : 0
  const profitIsNegative = data ? Number(data.profit) < 0 : false

  return (
    <Card
      className='!h-full !rounded-2xl !border-slate-200/80 !shadow-sm'
      title={
        <Flex align='center' gap={10}>
          <span className='flex size-8 items-center justify-center rounded-lg bg-blue-50 text-blue-600'>
            <DollarOutlined />
          </span>
          <span>Doanh thu &amp; lợi nhuận</span>
        </Flex>
      }
      extra={
        <Select
          size='small'
          value={period}
          options={PERIOD_OPTIONS}
          onChange={onPeriodChange}
          className='w-[190px]'
          aria-label='Chọn kỳ thống kê doanh thu'
        />
      }
    >
      {period === 'CUSTOM' && (
        <div className='mb-3'>
          <DatePicker.RangePicker
            size='small'
            value={customRange}
            allowClear={false}
            format='DD/MM/YYYY'
            placeholder={['Từ ngày', 'Đến ngày']}
            disabledDate={(current) => current.isAfter(dayjs(), 'day')}
            onChange={(values) => {
              if (values?.[0] && values?.[1]) onCustomRangeChange([values[0], values[1]])
            }}
            className='w-full sm:w-[280px]'
          />
          <div className='mt-1 text-[11px] text-slate-400'>Tối đa 366 ngày.</div>
        </div>
      )}

      {resource.error ? (
        <Alert
          type='error'
          showIcon
          message='Không tải được doanh thu'
          description={resource.error}
          action={
            <Button size='small' onClick={onRetry}>
              Thử lại
            </Button>
          }
        />
      ) : resource.isLoading && !data ? (
        <Skeleton active paragraph={{ rows: 3 }} />
      ) : data ? (
        <div>
          <div className='mb-3 text-xs font-medium text-slate-500'>{formatPeriodRange(data.fromDate, data.toDate)}</div>

          <div className='grid gap-3 sm:grid-cols-2 xl:grid-cols-4'>
            <KpiTile
              label='Doanh thu'
              value={money(Number(data.revenue))}
              icon={<ArrowUpOutlined />}
              iconClass='bg-blue-50 text-blue-600'
              hint={`${formatNumber(Number(data.orderCount))} đơn hoàn tất`}
              compare={renderRevenueCompare(data)}
            />
            <KpiTile
              label='Lợi nhuận'
              value={money(Number(data.profit))}
              icon={<RiseOutlined />}
              iconClass={profitIsNegative ? 'bg-rose-50 text-rose-600' : 'bg-emerald-50 text-emerald-600'}
              valueClass={profitIsNegative ? 'text-rose-600' : 'text-emerald-600'}
              hint={`Biên lợi nhuận ${formatPercent(margin)}`}
              compare={renderProfitCompare(data)}
            />
            <KpiTile
              label='Giá vốn hàng bán'
              value={money(Number(data.cogs))}
              icon={<ShoppingCartOutlined />}
              iconClass='bg-amber-50 text-amber-600'
              hint={`Tính ${formatNumber(Number(data.orderCount))} hóa đơn hoàn tất`}
            />
            <KpiTile
              label='Chi phí nhân sự'
              value={money(Number(data.staffCost))}
              icon={<TeamOutlined />}
              iconClass='bg-violet-50 text-violet-600'
              hint='Theo số ngày trong kỳ'
            />
          </div>

          <div className='mt-3 rounded-xl bg-slate-50 px-3 py-2 text-xs text-slate-500'>
            Lợi nhuận = doanh thu − giá vốn − chi phí nhân sự. Tháng chưa chốt lương sẽ được tạm tính theo lương cơ bản.
          </div>
        </div>
      ) : (
        <Empty
          image={Empty.PRESENTED_IMAGE_SIMPLE}
          description={period === 'CUSTOM' ? 'Chọn khoảng ngày cần xem' : 'Chưa có dữ liệu doanh thu'}
        />
      )}
    </Card>
  )
}

export type { RevenueSummaryProps }
export default RevenueSummaryCard
