import { Card, Money, Progress, StatCard, StateView, Tag, formatMoney } from '@/shared/design-system'
import type { DebtSummary } from '@/shared/types/dashboard.type'
import { formatNumber } from '@/shared/utils/number.util'
import type { DashboardResource } from '../../hooks/use-dashboard'
import { formatPercent } from '../../dashboard.util'
import { BlockError, BlockLoading } from '../block-state'

interface DebtSummaryCardProps {
  resource: DashboardResource<DebtSummary>
  onRetry: () => void
}

const Hint = ({ children }: { children: string }) => <span className='text-text-muted text-xs'>{children}</span>

const DebtSummaryCard = ({ resource, onRetry }: DebtSummaryCardProps) => {
  const data = resource.data
  const suppliers = data?.topSuppliers ?? []
  const overdueRate =
    data && Number(data.totalPayable) > 0 ? Number(data.payableOverdue) / Number(data.totalPayable) : 0
  const overduePercent = Math.min(100, Math.max(0, overdueRate * 100))

  return (
    <Card
      className='h-full'
      title='Phải trả nhà cung cấp'
      icon='wallet'
      actions={
        data ? (
          <Tag tone={Number(data.payableOverdue) > 0 ? 'danger' : 'neutral'}>
            {formatNumber(Number(data.supplierCount))} nhà cung cấp
          </Tag>
        ) : null
      }
    >
      {resource.error ? (
        <BlockError title='Không tải được công nợ' message={resource.error} onRetry={onRetry} />
      ) : resource.isLoading && !data ? (
        <BlockLoading label='Đang tải công nợ' lines={5} />
      ) : data ? (
        <div>
          <div className='grid gap-3 sm:grid-cols-2'>
            <StatCard
              label='Tổng phải trả nhà cung cấp'
              icon='wallet'
              value={<Money value={Number(data.totalPayable)} compact />}
              footer={<Hint>{`${formatNumber(Number(data.payableCount))} phiếu nhập còn nợ`}</Hint>}
            />
            <StatCard
              label='Phải trả quá hạn'
              icon='clock-circle'
              value={
                <Money
                  value={Number(data.payableOverdue)}
                  compact
                  tone={Number(data.payableOverdue) > 0 ? 'negative' : 'none'}
                />
              }
              footer={
                <div className='flex flex-col gap-1.5'>
                  <Hint>{`${formatPercent(overdueRate)} tổng phải trả`}</Hint>
                  <Progress value={overduePercent} tone='warning' />
                </div>
              }
            />
          </div>

          <div className='mt-4 space-y-2'>
            <div className='flex flex-wrap items-center justify-between gap-2'>
              <span className='text-text-muted text-xs font-medium tracking-wide uppercase'>Nhà cung cấp còn nợ</span>
              <span className='text-text-muted text-[11px]'>Đầu kỳ → Cuối kỳ</span>
            </div>

            {suppliers.length > 0 ? (
              <div
                className='app-dashboard-list mt-2 space-y-2'
                role='region'
                aria-label='Danh sách nhà cung cấp còn nợ'
                tabIndex={0}
              >
                {suppliers.map((supplier) => (
                  <div key={supplier.id} className='border-border-subtle rounded-control border px-3 py-2.5'>
                    <div className='flex items-start justify-between gap-3'>
                      <div className='min-w-0'>
                        <div className='text-text-strong truncate text-sm font-medium'>{supplier.name}</div>
                        <div className='text-text-muted sb-mono truncate text-xs'>{supplier.code}</div>
                      </div>
                      <div className='shrink-0 text-right'>
                        <div className='text-status-danger-fg sb-num text-sm font-semibold'>
                          {formatMoney(Number(supplier.totalDebt))}
                        </div>
                        <div className='text-text-muted text-[11px]'>cuối kỳ</div>
                      </div>
                    </div>

                    {/* Luôn đủ 3 cột cố định (Đầu kỳ | Phát sinh | Quá hạn) để các thẻ nhà cung cấp thẳng hàng với nhau */}
                    <div className='border-border-subtle mt-2.5 grid grid-cols-3 gap-2 border-t pt-2.5 text-xs'>
                      <div className='min-w-0 text-left'>
                        <div className='text-text-muted text-[11px]'>Đầu kỳ</div>
                        <div className='text-text-body sb-num font-medium whitespace-nowrap'>
                          {formatMoney(Number(supplier.openingBalance))}
                        </div>
                      </div>
                      <div className='min-w-0 text-center'>
                        <div className='text-text-muted text-[11px]'>Phát sinh</div>
                        <div className='text-status-danger-fg sb-num font-medium whitespace-nowrap'>
                          +{formatMoney(Number(supplier.orderDebt))}
                        </div>
                      </div>
                      <div className='min-w-0 text-right'>
                        <div className='text-text-muted text-[11px]'>Quá hạn</div>
                        {Number(supplier.overdueDebt) > 0 ? (
                          <div className='text-status-danger-fg sb-num font-semibold whitespace-nowrap'>
                            {formatMoney(Number(supplier.overdueDebt))}
                          </div>
                        ) : (
                          <div className='text-text-disabled'>—</div>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <StateView compact kind='empty' title='Không có nhà cung cấp nào còn nợ' />
            )}
          </div>
        </div>
      ) : null}
    </Card>
  )
}

export type { DebtSummaryCardProps }
export default DebtSummaryCard
