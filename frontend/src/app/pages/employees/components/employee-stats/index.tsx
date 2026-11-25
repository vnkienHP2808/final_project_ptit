import { StatCard } from '@/shared/design-system'

interface EmployeeStatsProps {
  isLoading: boolean
  total: number
  stats: { working: number; probation: number; departments: number }
}

const footer = (text: string) => <span className='text-text-muted text-xs'>{text}</span>

// Tổng lấy từ server; ba số còn lại chỉ tính trên trang đang xem như bản cũ
const EmployeeStats = ({ isLoading, total, stats }: EmployeeStatsProps) => {
  const show = (value: number) => (isLoading ? '—' : value.toLocaleString('vi-VN'))
  return (
    <div className='grid grid-cols-2 gap-3 lg:grid-cols-4'>
      <StatCard label='Tổng nhân viên' icon='team' value={show(total)} footer={footer('Toàn bộ hồ sơ')} />
      <StatCard
        label='Đang làm việc'
        icon='user'
        value={<span className='text-status-success-fg'>{show(stats.working)}</span>}
        footer={footer('Trong trang hiện tại')}
      />
      <StatCard
        label='Thử việc'
        icon='clock-circle'
        value={<span className='text-status-warning-fg'>{show(stats.probation)}</span>}
        footer={footer('Trong trang hiện tại')}
      />
      <StatCard
        label='Phòng ban'
        icon='appstore'
        value={<span className='text-text-link'>{show(stats.departments)}</span>}
        footer={footer('Trong trang hiện tại')}
      />
    </div>
  )
}

export default EmployeeStats
