import { Alert, Button, Card, Empty, Flex, Progress, Skeleton, Tag } from 'antd'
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
  const suppliers = data?.topSuppliers ?? []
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
          <span>Phải trả nhà cung cấp</span>
        </Flex>
      }
      extra={
        data ? (
          <Tag color={Number(data.payableOverdue) > 0 ? 'red' : 'default'} className='!mr-0'>
            {formatNumber(Number(data.supplierCount))} nhà cung cấp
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
        <Skeleton active paragraph={{ rows: 5 }} />
      ) : data ? (
        <div>
          <div className='grid gap-3 sm:grid-cols-2'>
            <div className='rounded-xl border border-rose-100 bg-rose-50/70 p-4'>
              <div className='text-xs font-medium text-rose-700'>Tổng phải trả nhà cung cấp</div>
              <div className='mt-1 text-xl font-semibold text-rose-700'>
                {formatCurrency(Number(data.totalPayable))}
              </div>
              <div className='mt-0.5 text-xs text-rose-600'>
                {formatNumber(Number(data.payableCount))} phiếu nhập còn nợ
              </div>
            </div>
            <div className='rounded-xl border border-amber-100 bg-amber-50/70 p-4'>
              <div className='text-xs font-medium text-amber-700'>Phải trả quá hạn</div>
              <div className='mt-1 text-xl font-semibold text-amber-700'>
                {formatCurrency(Number(data.payableOverdue))}
              </div>
              <div className='mt-0.5 text-xs text-amber-600'>{formatPercent(overdueRate)} tổng phải trả</div>
              <Progress
                percent={overduePercent}
                showInfo={false}
                size='small'
                strokeColor='#f59e0b'
                trailColor='#fef3c7'
                className='!mt-1 !mb-0'
              />
            </div>
          </div>

          <div className='mt-4 space-y-2'>
            <Flex align='center' justify='space-between' gap={8} wrap='wrap'>
              <span className='text-xs font-medium tracking-wide text-slate-400 uppercase'>Nhà cung cấp còn nợ</span>
              <span className='text-[11px] text-slate-400'>Đầu kỳ → Cuối kỳ</span>
            </Flex>

            {suppliers.length > 0 ? (
              suppliers.map((supplier) => (
                <div key={supplier.id} className='rounded-xl border border-slate-200/80 px-3 py-2.5'>
                  <Flex justify='space-between' align='flex-start' gap={12}>
                    <div className='min-w-0'>
                      <div className='truncate text-sm font-medium text-slate-800'>{supplier.name}</div>
                      <div className='truncate text-xs text-slate-500'>{supplier.code}</div>
                    </div>
                    <div className='shrink-0 text-right'>
                      <div className='text-sm font-semibold text-rose-600'>
                        {formatCurrency(Number(supplier.totalDebt))}
                      </div>
                      <div className='text-[11px] text-slate-400'>cuối kỳ</div>
                    </div>
                  </Flex>

                  {/* Luôn đủ 3 cột cố định (Đầu kỳ | Phát sinh | Quá hạn) để các thẻ nhà cung cấp thẳng hàng với nhau */}
                  <div className='mt-2.5 grid grid-cols-3 gap-2 border-t border-slate-100 pt-2.5 text-xs'>
                    <div className='min-w-0 text-left'>
                      <div className='text-[11px] text-slate-400'>Đầu kỳ</div>
                      <div className='font-medium whitespace-nowrap text-slate-700'>
                        {formatCurrency(Number(supplier.openingBalance))}
                      </div>
                    </div>
                    <div className='min-w-0 text-center'>
                      <div className='text-[11px] text-slate-400'>Phát sinh</div>
                      <div className='font-medium whitespace-nowrap text-rose-600'>
                        +{formatCurrency(Number(supplier.orderDebt))}
                      </div>
                    </div>
                    <div className='min-w-0 text-right'>
                      <div className='text-[11px] text-slate-400'>Quá hạn</div>
                      {Number(supplier.overdueDebt) > 0 ? (
                        <div className='font-semibold whitespace-nowrap text-red-600'>
                          {formatCurrency(Number(supplier.overdueDebt))}
                        </div>
                      ) : (
                        <div className='text-slate-300'>—</div>
                      )}
                    </div>
                  </div>
                </div>
              ))
            ) : (
              <Empty
                image={Empty.PRESENTED_IMAGE_SIMPLE}
                description={<span className='text-slate-500'>Không có nhà cung cấp nào còn nợ</span>}
                className='!my-2'
              />
            )}

            {Number(data.supplierCount) > suppliers.length && (
              <div className='text-xs text-slate-400'>
                Đang hiển thị {suppliers.length}/{formatNumber(Number(data.supplierCount))} nhà cung cấp có công nợ.
              </div>
            )}
          </div>
        </div>
      ) : null}
    </Card>
  )
}

export type { DebtSummaryCardProps }
export default DebtSummaryCard
