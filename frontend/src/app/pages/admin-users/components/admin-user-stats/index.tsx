import type { KeyboardEvent, ReactNode } from 'react'
import { Card, Flex, Typography } from 'antd'
import { CheckCircleOutlined, LockOutlined, StopOutlined, TeamOutlined } from '@ant-design/icons'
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

interface StatCardProps {
  label: string
  value: number
  hint: string
  icon: ReactNode
  iconClassName: string
  valueClassName: string
  isActive: boolean
  isLoading: boolean
  onClick: () => void
}

const StatCard = ({
  label,
  value,
  hint,
  icon,
  iconClassName,
  valueClassName,
  isActive,
  isLoading,
  onClick
}: StatCardProps) => {
  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      onClick()
    }
  }

  return (
    <Card
      role='button'
      tabIndex={0}
      aria-pressed={isActive}
      onClick={onClick}
      onKeyDown={handleKeyDown}
      className={`!cursor-pointer !rounded-2xl !shadow-sm transition-all hover:-translate-y-0.5 hover:!shadow-md ${
        isActive ? '!border-blue-500 ring-2 ring-blue-200' : '!border-slate-200/80'
      }`}
      styles={{ body: { padding: 18 } }}
    >
      <Flex align='flex-start' justify='space-between' gap={12}>
        <div className='min-w-0'>
          <Typography.Text className='text-xs font-medium tracking-wide text-slate-500 uppercase'>
            {label}
          </Typography.Text>
          <div className={`mt-1 text-2xl leading-tight font-semibold ${valueClassName}`}>{isLoading ? '—' : value}</div>
          <div className='mt-1 truncate text-xs text-slate-400'>{hint}</div>
        </div>
        <Flex align='center' justify='center' className={`size-10 shrink-0 rounded-xl text-lg ${iconClassName}`}>
          {icon}
        </Flex>
      </Flex>
    </Card>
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
    <StatCard
      label='Tổng tài khoản'
      value={total}
      hint='Bao gồm tài khoản đã vô hiệu hoá'
      icon={<TeamOutlined />}
      iconClassName='bg-indigo-50 text-indigo-600'
      valueClassName='text-slate-800'
      isActive={!selectedStatus && showInactive}
      isLoading={isLoading}
      onClick={onShowAll}
    />
    <StatCard
      label='Đang hoạt động'
      value={active}
      hint='Có thể đăng nhập'
      icon={<CheckCircleOutlined />}
      iconClassName='bg-emerald-50 text-emerald-600'
      valueClassName='text-emerald-600'
      isActive={selectedStatus === 'ACTIVE'}
      isLoading={isLoading}
      onClick={() => onSelectStatus('ACTIVE')}
    />
    <StatCard
      label='Đã khóa'
      value={locked}
      hint='Phiên đăng nhập đã thu hồi'
      icon={<LockOutlined />}
      iconClassName='bg-red-50 text-red-500'
      valueClassName='text-red-500'
      isActive={selectedStatus === 'LOCKED'}
      isLoading={isLoading}
      onClick={() => onSelectStatus('LOCKED')}
    />
    <StatCard
      label='Đã vô hiệu hoá'
      value={inactive}
      hint='Đã xoá mềm, có thể kích hoạt lại'
      icon={<StopOutlined />}
      iconClassName='bg-slate-100 text-slate-500'
      valueClassName='text-slate-600'
      isActive={selectedStatus === 'INACTIVE'}
      isLoading={isLoading}
      onClick={() => onSelectStatus('INACTIVE')}
    />
  </div>
)

export default AdminUserStats
