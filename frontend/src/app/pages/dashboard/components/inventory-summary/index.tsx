import { Card, Money, StatCard, StateView, Tag } from '@/shared/design-system'
import type { InventorySummary } from '@/shared/types/dashboard.type'
import { formatNumber } from '@/shared/utils/number.util'
import type { DashboardResource } from '../../hooks/use-dashboard'
import { formatDecimal } from '../../dashboard.util'
import { BlockError, BlockLoading } from '../block-state'

interface InventorySummaryCardProps {
  resource: DashboardResource<InventorySummary>
  onRetry: () => void
}

const Hint = ({ children }: { children: string }) => <span className='text-text-muted text-xs'>{children}</span>

const InventorySummaryCard = ({ resource, onRetry }: InventorySummaryCardProps) => {
  const data = resource.data
  const items = data?.lowStockItems ?? []

  return (
    <Card
      className='h-full'
      title='Tồn kho'
      icon='inbox'
      actions={
        data ? (
          <Tag tone={data.lowStockCount > 0 ? 'warning' : 'success'}>
            {formatNumber(Number(data.lowStockCount))} biến thể sắp hết
          </Tag>
        ) : null
      }
    >
      {resource.error ? (
        <BlockError title='Không tải được tồn kho' message={resource.error} onRetry={onRetry} />
      ) : resource.isLoading && !data ? (
        <BlockLoading label='Đang tải tồn kho' lines={5} />
      ) : data ? (
        <div>
          <div className='grid gap-3 sm:grid-cols-2'>
            <StatCard
              label='Tổng giá trị tồn kho'
              icon='inbox'
              value={<Money value={Number(data.totalValue)} compact />}
              footer={<Hint>Theo giá vốn hiện tại</Hint>}
            />
            <StatCard
              label='Biến thể dưới mức tối thiểu'
              icon='warning'
              value={formatNumber(Number(data.lowStockCount))}
              footer={<Hint>Cuộn danh sách bên dưới để xem tất cả</Hint>}
            />
          </div>

          {items.length > 0 ? (
            <div className='mt-4'>
              <div className='text-text-muted text-xs font-medium tracking-wide uppercase'>Cần nhập thêm hàng</div>
              <div
                className='app-dashboard-list mt-2 space-y-2'
                role='region'
                aria-label='Danh sách biến thể sắp hết hàng'
                tabIndex={0}
              >
                {items.map((item) => (
                  <div
                    key={item.variantId}
                    className='border-border-subtle rounded-control flex items-center justify-between gap-3 border px-3 py-2.5'
                  >
                    <div className='min-w-0'>
                      <div className='text-text-strong truncate text-sm font-medium'>{item.productName}</div>
                      <div className='text-text-muted truncate text-xs'>
                        {item.variantName} · SKU <span className='sb-mono'>{item.sku}</span>
                      </div>
                    </div>
                    <div className='shrink-0 text-right'>
                      <div
                        className={
                          Number(item.stock) <= 0
                            ? 'text-status-danger-fg sb-num text-sm font-semibold'
                            : 'text-status-warning-fg sb-num text-sm font-semibold'
                        }
                      >
                        {formatDecimal(Number(item.stock), 2)}
                      </div>
                      <div className='text-text-muted text-[11px]'>
                        tối thiểu {formatDecimal(Number(item.minimumStock), 2)}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <StateView
              compact
              kind='empty'
              title={
                data.lowStockCount === 0 ? 'Không có biến thể nào sắp hết hàng' : 'Chưa tải được danh sách biến thể'
              }
            />
          )}
        </div>
      ) : (
        <StateView compact kind='empty' title='Chưa có dữ liệu tồn kho' />
      )}
    </Card>
  )
}

export type { InventorySummaryCardProps }
export default InventorySummaryCard
