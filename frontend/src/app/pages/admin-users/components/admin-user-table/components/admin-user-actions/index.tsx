import { Button, Flex, Tooltip } from 'antd'
import { CheckCircleOutlined, DeleteOutlined, EditOutlined, LockOutlined, UnlockOutlined } from '@ant-design/icons'
import type { AdminUser } from '@/shared/types/admin-user.type'
import { canManageUser } from '../../../../admin-user.util'

interface AdminUserActionsProps {
  user: AdminUser
  currentUserId: number
  actorIsPrivileged: boolean
  onEdit: (user: AdminUser) => void
  onToggleLock: (user: AdminUser) => void
  onDeactivate: (user: AdminUser) => void
}

const AdminUserActions = ({
  user,
  currentUserId,
  actorIsPrivileged,
  onEdit,
  onToggleLock,
  onDeactivate
}: AdminUserActionsProps) => {
  const canManage = canManageUser(user, actorIsPrivileged)
  const isSelf = user.id === currentUserId
  const isLocked = user.status === 'LOCKED'
  const isInactive = user.status === 'INACTIVE'
  const actionLabel = isLocked ? 'Mở khóa' : isInactive ? 'Kích hoạt' : 'Khóa'
  const actionIcon = isLocked ? <UnlockOutlined /> : isInactive ? <CheckCircleOutlined /> : <LockOutlined />

  const lockTooltip = !canManage
    ? 'Chỉ ADMIN/OWNER được thao tác tài khoản quản trị'
    : isSelf && !isLocked
      ? 'Bạn không thể tự khóa tài khoản đang đăng nhập'
      : `${actionLabel} tài khoản`

  const deactivateTooltip = !canManage
    ? 'Chỉ ADMIN/OWNER được thao tác tài khoản quản trị'
    : isSelf
      ? 'Bạn không thể tự vô hiệu hoá tài khoản đang đăng nhập'
      : 'Vô hiệu hoá tài khoản'

  return (
    <Flex justify='flex-end' gap={2}>
      <Tooltip title={canManage ? 'Chỉnh sửa tài khoản' : 'Chỉ ADMIN/OWNER được thao tác tài khoản quản trị'}>
        <span>
          <Button
            type='text'
            icon={<EditOutlined />}
            disabled={!canManage}
            onClick={() => onEdit(user)}
            aria-label={`Chỉnh sửa tài khoản ${user.fullName}`}
          />
        </span>
      </Tooltip>
      <Tooltip title={lockTooltip}>
        <span>
          <Button
            type='text'
            danger={!isLocked}
            icon={actionIcon}
            disabled={!canManage || (isSelf && !isLocked)}
            onClick={() => onToggleLock(user)}
            aria-label={`${actionLabel} tài khoản ${user.fullName}`}
          />
        </span>
      </Tooltip>
      {!isInactive && (
        <Tooltip title={deactivateTooltip}>
          <span>
            <Button
              type='text'
              danger
              icon={<DeleteOutlined />}
              disabled={!canManage || isSelf}
              onClick={() => onDeactivate(user)}
              aria-label={`Vô hiệu hoá tài khoản ${user.fullName}`}
            />
          </span>
        </Tooltip>
      )}
    </Flex>
  )
}

export default AdminUserActions
