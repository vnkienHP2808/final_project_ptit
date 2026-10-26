import { Avatar, Flex, Tag, Typography } from 'antd'
import type { AdminUser } from '@/shared/types/admin-user.type'
import { USER_STATUS_META } from '../../../../admin-user.constant'
import { formatUserDate, getAvatarColor, getInitials } from '../../../../admin-user.util'

interface AccountSummaryProps {
  user: AdminUser | null
  fullname: string
}

const AccountSummary = ({ user, fullname }: AccountSummaryProps) => {
  if (user) {
    return (
      <Flex align='center' gap={12} wrap className='rounded-2xl border border-slate-200 bg-slate-50/80 px-4 py-3'>
        <Avatar size={44} style={{ backgroundColor: getAvatarColor(user.id) }} className='shrink-0 font-semibold'>
          {getInitials(user.fullName)}
        </Avatar>
        <div className='min-w-0 flex-1'>
          <Flex align='center' gap={8} wrap>
            <Typography.Text strong className='text-slate-800'>
              {user.fullName}
            </Typography.Text>
            <Tag color={USER_STATUS_META[user.status].color} className='!mr-0'>
              {USER_STATUS_META[user.status].label}
            </Tag>
          </Flex>
          <div className='text-xs text-slate-500'>
            @{user.username} • {user.email}
          </div>
          <div className='mt-0.5 text-[11px] text-slate-400'>Tạo ngày {formatUserDate(user.createdAt)}</div>
        </div>
      </Flex>
    )
  }

  return (
    <Flex align='center' gap={12} className='rounded-2xl border border-blue-100 bg-blue-50/60 px-4 py-3'>
      <Avatar size={44} className='shrink-0 !bg-blue-600 font-semibold'>
        {getInitials(fullname)}
      </Avatar>
      <div className='min-w-0'>
        <div className='truncate text-sm font-semibold text-slate-800'>{fullname.trim() || 'Tài khoản mới'}</div>
        <div className='text-xs text-slate-500'>Tài khoản sẽ nhận thông tin đăng nhập qua email sau khi tạo.</div>
      </div>
    </Flex>
  )
}

export default AccountSummary
