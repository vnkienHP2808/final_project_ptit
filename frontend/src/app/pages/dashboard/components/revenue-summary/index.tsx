import { Alert, Button, Card, Empty, Flex, Select, Skeleton, Tag } from 'antd'
import type { ReactNode } from 'react'
import { ArrowUpOutlined, DollarOutlined, RiseOutlined, ShoppingCartOutlined, TeamOutlined } from '@ant-design/icons'
import type { DashboardPeriod, RevenueSummary } from '@/shared/types/dashboard.type'
import { formatCurrency, formatNumber } from '@/shared/utils/number.util'
import type { DashboardResource } from '../../hooks/use-dashboard'
import { PERIOD_OPTIONS, formatPercent, formatPeriodRange } from '../../dashboard.util'

interface KpiTileProps {
  label: string
  value: string
  icon: ReactNode
  iconClass: string
  valueClass?: string
  hint?: string
}

const KpiTile = ({ label, value, icon, iconClass, valueClass = 'text-slate-800', hint }: KpiTileProps) => (
  <div className='rounded-xl border border-slate-200/80 bg-white p-3.5'>
    <div className='flex items-center gap-2 text-xs font-medium text-slate-500'>
      <span className={`flex size-7 items-center justify-center rounded-lg ${iconClass}`}>{icon}</span>
      {label}
    </div>
    <div className={`mt-2 text-lg font-semibold ${valueClass}`}>{value}</div>
    {hint && <div className='mt-0.5 text-xs text-slate-400'>{hint}</div>}
  </div>
)

interface RevenueSummaryProps {
  resource: DashboardResource<RevenueSummary>
  period: DashboardPeriod
  onPeriodChange: (period: DashboardPeriod) => void
  onRetry: () => void
}

const RevenueSummaryCard = ({ resource, period, onPeriodChange, onRetry }: RevenueSummaryProps) => {
  const data = resource.data
  const margin = data && data.revenue > 0 ? data.profit / data.revenue : 0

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
          className='w-[130px]'
          aria-label='Chọn kỳ thống kê doanh thu'
        />
      }
    >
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
          <Flex align='center' justify='space-between' gap={8} wrap='wrap' className='mb-3'>
            <span className='text-xs font-medium text-slate-500'>{formatPeriodRange(data.fromDate, data.toDate)}</span>
            <Tag color='blue' className='!mr-0'>
              {formatNumber(Number(data.orderCount))} hóa đơn hoàn tất
            </Tag>
          </Flex>

          <div className='grid gap-3 sm:grid-cols-2 xl:grid-cols-4'>
            <KpiTile
              label='Doanh thu'
              value={formatCurrency(Number(data.revenue))}
              icon={<ArrowUpOutlined />}
              iconClass='bg-blue-50 text-blue-600'
              hint={`${formatNumber(Number(data.orderCount))} đơn hoàn tất`}
            />
            <KpiTile
              label='Lợi nhuận'
              value={formatCurrency(Number(data.profit))}
              icon={<RiseOutlined />}
              iconClass={Number(data.profit) < 0 ? 'bg-rose-50 text-rose-600' : 'bg-emerald-50 text-emerald-600'}
              valueClass={Number(data.profit) < 0 ? 'text-rose-600' : 'text-emerald-600'}
              hint={`Biên lợi nhuận ${formatPercent(margin)}`}
            />
            <KpiTile
              label='Giá vốn hàng bán'
              value={formatCurrency(Number(data.cogs))}
              icon={<ShoppingCartOutlined />}
              iconClass='bg-amber-50 text-amber-600'
              hint='Tính trên hóa đơn đã hoàn tất'
            />
            <KpiTile
              label='Chi phí nhân sự'
              value={formatCurrency(Number(data.staffCost))}
              icon={<TeamOutlined />}
              iconClass='bg-violet-50 text-violet-600'
              hint='Phân bổ theo số ngày trong kỳ'
            />
          </div>

          <div className='mt-3 rounded-xl bg-slate-50 px-3 py-2 text-xs text-slate-500'>
            Lợi nhuận = doanh thu − giá vốn − chi phí nhân sự. Tháng chưa chốt lương sẽ được tạm tính theo lương cơ bản.
          </div>
        </div>
      ) : (
        <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description='Chưa có dữ liệu doanh thu' />
      )}
    </Card>
  )
}

export type { RevenueSummaryProps }
export default RevenueSummaryCard
