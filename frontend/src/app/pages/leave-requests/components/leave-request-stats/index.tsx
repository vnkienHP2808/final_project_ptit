import { StatCard } from '@/shared/design-system'

interface LeaveRequestStatsProps {
  total: number
  pending: number
  approved: number
  rejected: number
}

const Hint = ({ children }: { children: string }) => <span className='text-text-muted text-xs'>{children}</span>

// Tổng lấy từ API; ba ô còn lại đếm trên trang đang xem
const LeaveRequestStats = ({ total, pending, approved, rejected }: LeaveRequestStatsProps) => (
  <div className='grid grid-cols-2 gap-3 lg:grid-cols-4'>
    <StatCard label='Tổng đơn' icon='file-text' value={total} footer={<Hint>Tất cả đơn nghỉ</Hint>} />
    <StatCard
      label='Chờ duyệt'
      icon='clock-circle'
      value={<span className='text-amber-600'>{pending}</span>}
      footer={<Hint>Trong trang hiện tại</Hint>}
    />
    <StatCard
      label='Đã duyệt'
      icon='check-circle'
      value={<span className='text-emerald-600'>{approved}</span>}
      footer={<Hint>Trong trang hiện tại</Hint>}
    />
    <StatCard
      label='Từ chối'
      icon='close-circle'
      value={<span className='text-red-600'>{rejected}</span>}
      footer={<Hint>Trong trang hiện tại</Hint>}
    />
  </div>
)

export default LeaveRequestStats
