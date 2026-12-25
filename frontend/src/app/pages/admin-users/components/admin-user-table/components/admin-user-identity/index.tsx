import { Avatar, Tag } from '@/shared/design-system'
import type { AdminUser } from '@/shared/types/admin-user.type'

interface AdminUserIdentityProps {
  user: AdminUser
  isSelf: boolean
}

const AdminUserIdentity = ({ user, isSelf }: AdminUserIdentityProps) => (
  <div className='flex items-center gap-2.5'>
    <Avatar name={user.fullName} size={36} tone={isSelf ? 'blue' : 'slate'} />
    <div className='min-w-0'>
      <div className='flex flex-wrap items-center gap-1.5'>
        <span className='sb-table__primary'>{user.fullName}</span>
        {isSelf && <Tag tone='info'>Bạn</Tag>}
      </div>
      <div className='text-text-secondary text-xs'>@{user.username}</div>
      <div className='text-text-muted truncate text-xs'>{user.email}</div>
    </div>
  </div>
)

export default AdminUserIdentity
