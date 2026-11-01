import { IconButton, Tooltip } from '@/shared/design-system'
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

const RESTRICTED_MESSAGE = 'Chỉ ADMIN/OWNER được thao tác tài khoản quản trị'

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
  const actionIcon = isLocked ? 'unlock' : isInactive ? 'check-circle' : 'lock'

  const lockTooltip = !canManage
    ? RESTRICTED_MESSAGE
    : isSelf && !isLocked
      ? 'Bạn không thể tự khóa tài khoản đang đăng nhập'
      : `${actionLabel} tài khoản`

  const deactivateTooltip = !canManage
    ? RESTRICTED_MESSAGE
    : isSelf
      ? 'Bạn không thể tự vô hiệu hoá tài khoản đang đăng nhập'
      : 'Vô hiệu hoá tài khoản'

  // aria-label giữ tên người dùng như cũ; Tooltip riêng để nút bị khóa vẫn giải thích được lý do
  return (
    <div className='flex justify-end gap-0.5'>
      <Tooltip content={canManage ? 'Chỉnh sửa tài khoản' : RESTRICTED_MESSAGE}>
        <IconButton
          icon='edit'
          size='sm'
          tooltip={false}
          label={`Chỉnh sửa tài khoản ${user.fullName}`}
          disabled={!canManage}
          onClick={() => onEdit(user)}
        />
      </Tooltip>
      <Tooltip content={lockTooltip}>
        <IconButton
          icon={actionIcon}
          size='sm'
          tooltip={false}
          variant={isLocked ? 'ghost' : 'danger-ghost'}
          label={`${actionLabel} tài khoản ${user.fullName}`}
          disabled={!canManage || (isSelf && !isLocked)}
          onClick={() => onToggleLock(user)}
        />
      </Tooltip>
      {!isInactive && (
        <Tooltip content={deactivateTooltip}>
          <IconButton
            icon='delete'
            size='sm'
            tooltip={false}
            variant='danger-ghost'
            label={`Vô hiệu hoá tài khoản ${user.fullName}`}
            disabled={!canManage || isSelf}
            onClick={() => onDeactivate(user)}
          />
        </Tooltip>
      )}
    </div>
  )
}

export default AdminUserActions
