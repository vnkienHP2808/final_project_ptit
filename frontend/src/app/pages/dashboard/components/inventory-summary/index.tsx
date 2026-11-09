import { Alert, Button, Card, Empty, Flex, Skeleton, Tag } from 'antd'
import { InboxOutlined } from '@ant-design/icons'
import type { InventorySummary } from '@/shared/types/dashboard.type'
import { formatCurrency, formatNumber } from '@/shared/utils/number.util'
import type { DashboardResource } from '../../hooks/use-dashboard'
import { formatDecimal } from '../../dashboard.util'

interface InventorySummaryCardProps {
  resource: DashboardResource<InventorySummary>
  onRetry: () => void
}

const InventorySummaryCard = ({ resource, onRetry }: InventorySummaryCardProps) => {
  const data = resource.data
  const items = data?.lowStockItems ?? []

  return (
    <Card
      className='!h-full !rounded-2xl !border-slate-200/80 !shadow-sm'
      title={
        <Flex align='center' gap={10}>
          <span className='flex size-8 items-center justify-center rounded-lg bg-orange-50 text-orange-600'>
            <InboxOutlined />
          </span>
          <span>Tồn kho</span>
        </Flex>
      }
      extra={
        data ? (
          <Tag color={data.lowStockCount > 0 ? 'orange' : 'green'} className='!mr-0'>
            {formatNumber(Number(data.lowStockCount))} biến thể sắp hết
          </Tag>
        ) : null
      }
    >
      {resource.error ? (
        <Alert
          type='error'
          showIcon
          message='Không tải được tồn kho'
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
            <div className='rounded-xl border border-emerald-100 bg-emerald-50/70 p-4'>
              <div className='text-xs font-medium text-emerald-700'>Tổng giá trị tồn kho</div>
              <div className='mt-1 text-xl font-semibold text-emerald-700'>
                {formatCurrency(Number(data.totalValue))}
              </div>
              <div className='mt-0.5 text-xs text-emerald-600'>Theo giá vốn hiện tại</div>
            </div>
            <div className='rounded-xl border border-amber-100 bg-amber-50/70 p-4'>
              <div className='text-xs font-medium text-amber-700'>Biến thể dưới mức tối thiểu</div>
              <div className='mt-1 text-xl font-semibold text-amber-700'>
                {formatNumber(Number(data.lowStockCount))}
              </div>
              <div className='mt-0.5 text-xs text-amber-600'>Hiển thị tối đa 10 biến thể</div>
            </div>
          </div>

          {items.length > 0 ? (
            <div className='mt-4 space-y-2'>
              <div className='text-xs font-medium tracking-wide text-slate-400 uppercase'>Cần nhập thêm hàng</div>
              {items.map((item) => (
                <div
                  key={item.variantId}
                  className='flex items-center justify-between gap-3 rounded-xl border border-slate-200/80 px-3 py-2.5'
                >
                  <div className='min-w-0'>
                    <div className='truncate text-sm font-medium text-slate-800'>{item.productName}</div>
                    <div className='truncate text-xs text-slate-500'>
                      {item.variantName} · SKU {item.sku}
                    </div>
                  </div>
                  <div className='shrink-0 text-right'>
                    <div
                      className={
                        Number(item.stock) <= 0
                          ? 'text-sm font-semibold text-rose-600'
                          : 'text-sm font-semibold text-amber-600'
                      }
                    >
                      {formatDecimal(Number(item.stock), 2)}
                    </div>
                    <div className='text-[11px] text-slate-400'>
                      tối thiểu {formatDecimal(Number(item.minimumStock), 2)}
                    </div>
                  </div>
                </div>
              ))}
              {data.lowStockCount > items.length && (
                <div className='text-xs text-slate-400'>
                  Đang hiển thị {items.length}/{formatNumber(Number(data.lowStockCount))} biến thể sắp hết hàng.
                </div>
              )}
            </div>
          ) : (
            <Empty
              className='!mt-5'
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description={
                data.lowStockCount === 0 ? 'Không có biến thể nào sắp hết hàng' : 'Chưa tải được danh sách biến thể'
              }
            />
          )}
        </div>
      ) : (
        <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description='Chưa có dữ liệu tồn kho' />
      )}
    </Card>
  )
}

export type { InventorySummaryCardProps }
export default InventorySummaryCard
