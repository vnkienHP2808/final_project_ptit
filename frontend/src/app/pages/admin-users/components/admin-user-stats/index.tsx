import type { KeyboardEvent } from 'react'
import { StatCard, type IconName } from '@/shared/design-system'
import type { UserStatus } from '@/shared/types/admin-user.type'

interface AdminUserStatsProps {
  total: number
  active: number
  locked: number
  inactive: number
  isLoading: boolean
  selectedStatus?: UserStatus
  showInactive: boolean
  onSelectStatus: (status?: UserStatus) => void
  onShowAll: () => void
}

interface StatFilterCardProps {
  label: string
  value: number
  hint: string
  icon: IconName
  isActive: boolean
  isLoading: boolean
  onClick: () => void
}

// Thẻ số liệu bấm được để lọc bảng: bọc StatCard trong vùng role='button' có aria-pressed và phím Enter/Space
const StatFilterCard = ({ label, value, hint, icon, isActive, isLoading, onClick }: StatFilterCardProps) => {
  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      onClick()
    }
  }

  return (
    <div
      role='button'
      tabIndex={0}
      aria-pressed={isActive}
      onClick={onClick}
      onKeyDown={handleKeyDown}
      className={`rounded-card focus-visible:outline-border-focus cursor-pointer transition-shadow focus-visible:outline-2 focus-visible:outline-offset-2 ${
        isActive ? 'ring-border-focus ring-2' : 'hover:shadow-md'
      }`}
    >
      <StatCard
        label={label}
        value={isLoading ? '—' : value.toLocaleString('vi-VN')}
        icon={icon}
        footer={<span className='text-text-muted truncate text-xs'>{hint}</span>}
      />
    </div>
  )
}

const AdminUserStats = ({
  total,
  active,
  locked,
  inactive,
  isLoading,
  selectedStatus,
  showInactive,
  onSelectStatus,
  onShowAll
}: AdminUserStatsProps) => (
  <div className='grid grid-cols-2 gap-3 lg:grid-cols-4'>
    <StatFilterCard
      label='Tổng tài khoản'
      value={total}
      hint='Bao gồm tài khoản đã vô hiệu hoá'
      icon='team'
      isActive={!selectedStatus && showInactive}
      isLoading={isLoading}
      onClick={onShowAll}
    />
    <StatFilterCard
      label='Đang hoạt động'
      value={active}
      hint='Có thể đăng nhập'
      icon='check-circle'
      isActive={selectedStatus === 'ACTIVE'}
      isLoading={isLoading}
      onClick={() => onSelectStatus('ACTIVE')}
    />
    <StatFilterCard
      label='Đã khóa'
      value={locked}
      hint='Phiên đăng nhập đã thu hồi'
      icon='lock'
      isActive={selectedStatus === 'LOCKED'}
      isLoading={isLoading}
      onClick={() => onSelectStatus('LOCKED')}
    />
    <StatFilterCard
      label='Đã vô hiệu hoá'
      value={inactive}
      hint='Đã xoá mềm, có thể kích hoạt lại'
      icon='stop'
      isActive={selectedStatus === 'INACTIVE'}
      isLoading={isLoading}
      onClick={() => onSelectStatus('INACTIVE')}
    />
  </div>
)

export default AdminUserStats
