import { Avatar, Flex, Tag, Typography } from 'antd'
import type { AdminUser } from '@/shared/types/admin-user.type'
import { getAvatarColor, getInitials } from '../../../../admin-user.util'

interface AdminUserIdentityProps {
  user: AdminUser
  isSelf: boolean
}

const AdminUserIdentity = ({ user, isSelf }: AdminUserIdentityProps) => (
  <Flex align='center' gap={10}>
    <Avatar size={42} style={{ backgroundColor: getAvatarColor(user.id) }} className='shrink-0 font-semibold'>
      {getInitials(user.fullName)}
    </Avatar>
    <div className='min-w-0'>
      <Flex align='center' gap={6} wrap>
        <Typography.Text strong className='text-slate-800'>
          {user.fullName}
        </Typography.Text>
        {isSelf && (
          <Tag color='blue' className='!mr-0 text-[11px] leading-4'>
            Bạn
          </Tag>
        )}
      </Flex>
      <div className='text-xs text-slate-500'>@{user.username}</div>
      <div className='truncate text-xs text-slate-400'>{user.email}</div>
    </div>
  </Flex>
)

export default AdminUserIdentity
