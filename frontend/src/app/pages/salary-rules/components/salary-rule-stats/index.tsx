import { StatCard, type IconName } from '@/shared/design-system'

interface SalaryRuleStatsProps {
  total: number
  active: number
  upcoming: number
  expired: number
  isLoading: boolean
}

interface StatItem {
  label: string
  value: number
  hint: string
  icon: IconName
}

const SalaryRuleStats = ({ total, active, upcoming, expired, isLoading }: SalaryRuleStatsProps) => {
  const items: StatItem[] = [
    { label: 'Tổng quy tắc', value: total, hint: 'Toàn bộ tham số đã cấu hình', icon: 'unordered-list' },
    { label: 'Đang hiệu lực', value: active, hint: 'Được dùng khi tính lương', icon: 'check-circle' },
    { label: 'Sắp hiệu lực', value: upcoming, hint: 'Bắt đầu có hiệu lực trong tương lai', icon: 'clock-circle' },
    { label: 'Đã hết hiệu lực', value: expired, hint: 'Chỉ còn giá trị tra cứu lịch sử', icon: 'stop' }
  ]

  return (
    <div className='grid grid-cols-2 gap-3 lg:grid-cols-4'>
      {items.map((item) => (
        <StatCard
          key={item.label}
          label={item.label}
          icon={item.icon}
          value={isLoading ? '—' : item.value.toLocaleString('vi-VN')}
          footer={<span className='text-text-muted truncate text-xs'>{item.hint}</span>}
        />
      ))}
    </div>
  )
}

export default SalaryRuleStats
