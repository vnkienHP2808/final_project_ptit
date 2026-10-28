import { Alert, Button, Card, Flex, Progress, Skeleton, Tag } from 'antd'
import { WalletOutlined } from '@ant-design/icons'
import type { DebtSummary } from '@/shared/types/dashboard.type'
import { formatCurrency, formatNumber } from '@/shared/utils/number.util'
import type { DashboardResource } from '../../hooks/use-dashboard'
import { formatPercent } from '../../dashboard.util'

interface DebtSummaryCardProps {
  resource: DashboardResource<DebtSummary>
  onRetry: () => void
}

const DebtSummaryCard = ({ resource, onRetry }: DebtSummaryCardProps) => {
  const data = resource.data
  const overdueRate =
    data && Number(data.totalPayable) > 0 ? Number(data.payableOverdue) / Number(data.totalPayable) : 0
  const overduePercent = Math.min(100, Math.max(0, overdueRate * 100))

  return (
    <Card
      className='!h-full !rounded-2xl !border-slate-200/80 !shadow-sm'
      title={
        <Flex align='center' gap={10}>
          <span className='flex size-8 items-center justify-center rounded-lg bg-rose-50 text-rose-600'>
            <WalletOutlined />
          </span>
          <span>Công nợ</span>
        </Flex>
      }
      extra={
        data ? (
          <Tag color={Number(data.payableOverdue) > 0 ? 'red' : 'default'} className='!mr-0'>
            {formatNumber(Number(data.payableCount))} phiếu cần trả
          </Tag>
        ) : null
      }
    >
      {resource.error ? (
        <Alert
          type='error'
          showIcon
          message='Không tải được công nợ'
          description={resource.error}
          action={
            <Button size='small' onClick={onRetry}>
              Thử lại
            </Button>
          }
        />
      ) : resource.isLoading && !data ? (
        <Skeleton active paragraph={{ rows: 4 }} />
      ) : data ? (
        <div className='space-y-3'>
          <div className='rounded-xl border border-rose-100 bg-gradient-to-br from-rose-50 to-white p-4'>
            <Flex align='center' justify='space-between' gap={8} wrap='wrap'>
              <span className='text-xs font-medium text-rose-700'>Phải trả nhà cung cấp</span>
              <Tag color='red' className='!mr-0'>
                {formatNumber(Number(data.payableCount))} phiếu
              </Tag>
            </Flex>
            <div className='mt-1 text-2xl font-semibold text-rose-600'>{formatCurrency(Number(data.totalPayable))}</div>
            <Flex align='center' justify='space-between' className='mt-3 text-xs'>
              <span className='text-slate-500'>Trong đó quá hạn</span>
              <span className='font-medium text-rose-600'>{formatCurrency(Number(data.payableOverdue))}</span>
            </Flex>
            <Progress
              percent={overduePercent}
              showInfo={false}
              size='small'
              strokeColor='#f43f5e'
              trailColor='#ffe4e6'
              className='!mt-1 !mb-0'
            />
            <div className='mt-1 text-right text-[11px] text-slate-400'>
              {formatPercent(overdueRate)} tổng phải trả đã quá hạn
            </div>
          </div>

          <div className='rounded-xl border border-slate-200 bg-slate-50 p-4'>
            <Flex align='center' justify='space-between' gap={8} wrap='wrap'>
              <span className='text-xs font-medium text-slate-600'>Phải thu khách hàng</span>
              <Tag className='!mr-0'>{formatNumber(Number(data.receivableCount))} hóa đơn</Tag>
            </Flex>
            <div className='mt-1 text-2xl font-semibold text-slate-700'>
              {formatCurrency(Number(data.totalReceivable))}
            </div>
            <div className='mt-1 text-xs text-slate-400'>
              Hệ thống bán hàng thu tiền ngay nên công nợ khách hàng luôn bằng 0.
            </div>
          </div>
        </div>
      ) : null}
    </Card>
  )
}

export type { DebtSummaryCardProps }
export default DebtSummaryCard
