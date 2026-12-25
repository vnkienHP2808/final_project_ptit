import { Avatar, Badge, DateText } from '@/shared/design-system'
import type { AdminUser } from '@/shared/types/admin-user.type'
import { USER_STATUS_META } from '../../../../admin-user.constant'

interface AccountSummaryProps {
  user: AdminUser | null
  fullname: string
}

const AccountSummary = ({ user, fullname }: AccountSummaryProps) => {
  if (user) {
    const meta = USER_STATUS_META[user.status]
    return (
      <div className='rounded-card border-border-subtle bg-surface-subtle flex flex-wrap items-center gap-3 border px-4 py-3'>
        <Avatar name={user.fullName} size={44} />
        <div className='min-w-0 flex-1'>
          <div className='flex flex-wrap items-center gap-2'>
            <span className='text-text-strong font-semibold'>{user.fullName}</span>
            <Badge tone={meta.tone} icon={meta.icon} size='sm'>
              {meta.label}
            </Badge>
          </div>
          <div className='text-text-secondary text-xs'>
            @{user.username} • {user.email}
          </div>
          <div className='text-text-muted mt-0.5 text-[11px]'>
            Tạo ngày <DateText value={user.createdAt} />
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className='rounded-card border-status-info-border bg-status-info-bg flex items-center gap-3 border px-4 py-3'>
      <Avatar name={fullname.trim() || '?'} size={44} />
      <div className='min-w-0'>
        <div className='text-text-strong truncate text-sm font-semibold'>{fullname.trim() || 'Tài khoản mới'}</div>
        <div className='text-text-secondary text-xs'>Tài khoản sẽ nhận thông tin đăng nhập qua email sau khi tạo.</div>
      </div>
    </div>
  )
}

export default AccountSummary
