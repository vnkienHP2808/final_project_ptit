import { StatCard } from '@/shared/design-system'

interface TaxCategoryStatsProps {
  total: number
  active: number
  upcoming: number
  expired: number
  isLoading: boolean
}

const Hint = ({ children }: { children: string }) => (
  <span className='text-text-muted truncate text-xs'>{children}</span>
)

const TaxCategoryStats = ({ total, active, upcoming, expired, isLoading }: TaxCategoryStatsProps) => {
  // Lúc mới tải hiện gạch ngang để tránh nhảy layout
  const displayValue = (value: number) => (isLoading ? '—' : value)

  return (
    <div className='grid grid-cols-2 gap-3 lg:grid-cols-4'>
      <StatCard
        label='Tổng mức thuế'
        icon='tag'
        value={displayValue(total)}
        footer={<Hint>Tất cả phiên bản đã tạo</Hint>}
      />
      <StatCard
        label='Đang hiệu lực'
        icon='check-circle'
        value={<span className='text-status-success-fg'>{displayValue(active)}</span>}
        footer={<Hint>Có thể gán cho sản phẩm</Hint>}
      />
      <StatCard
        label='Sắp hiệu lực'
        icon='clock-circle'
        value={<span className='text-status-info-fg'>{displayValue(upcoming)}</span>}
        footer={<Hint>Chưa tới ngày bắt đầu</Hint>}
      />
      <StatCard
        label='Đã hết hiệu lực'
        icon='stop'
        value={<span className='text-text-secondary'>{displayValue(expired)}</span>}
        footer={<Hint>Chỉ dùng để tra cứu</Hint>}
      />
    </div>
  )
}

export default TaxCategoryStats
