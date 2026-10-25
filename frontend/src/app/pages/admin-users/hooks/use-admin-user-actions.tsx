import { useState } from 'react'
import { App } from 'antd'
import { DeleteOutlined, ExclamationCircleOutlined, UnlockOutlined } from '@ant-design/icons'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import adminUserService from '@/shared/services/admin-user.service'
import type { AdminUser, CreateAdminUserRequest, UpdateAdminUserRequest } from '@/shared/types/admin-user.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { canManageUser } from '../admin-user.util'

interface UseAdminUserActionsOptions {
  currentUserId: number
  actorIsPrivileged: boolean
  onReload: () => void
  onResetFilters: () => void
}

const useAdminUserActions = ({
  currentUserId,
  actorIsPrivileged,
  onReload,
  onResetFilters
}: UseAdminUserActionsOptions) => {
  const { showSuccess, showInfo, showError } = useNotificationHook()
  const { modal } = App.useApp()

  const [isFormOpen, setFormOpen] = useState(false)
  const [editingUser, setEditingUser] = useState<AdminUser | null>(null)

  const openCreateModal = () => {
    setEditingUser(null)
    setFormOpen(true)
  }

  const openEditModal = (target: AdminUser) => {
    if (!canManageUser(target, actorIsPrivileged)) {
      showError('Chỉ ADMIN/OWNER được thao tác tài khoản quản trị')
      return
    }
    setEditingUser(target)
    setFormOpen(true)
  }

  const closeFormModal = () => setFormOpen(false)

  const handleCreate = async (payload: CreateAdminUserRequest) => {
    try {
      const response = await adminUserService.create(payload)
      showSuccess(response.data.message)
      onResetFilters()
      onReload()
      return true
    } catch (error) {
      showError(getErrorMessage(error))
      return false
    }
  }

  const handleUpdate = async (userId: number, payload: UpdateAdminUserRequest) => {
    try {
      const response = await adminUserService.update(userId, payload)
      showSuccess(response.data.message)

      const previousRoles = editingUser?.roles ?? []
      const nextRoles = payload.roles ?? previousRoles
      const rolesChanged =
        nextRoles.length !== previousRoles.length || nextRoles.some((item) => !previousRoles.includes(item))
      if (userId === currentUserId && rolesChanged) {
        showInfo('Vai trò của bạn đã thay đổi. Hãy đăng nhập lại để áp dụng đầy đủ quyền mới.')
      }

      onReload()
      return true
    } catch (error) {
      showError(getErrorMessage(error))
      return false
    }
  }

  const handleToggleLock = (target: AdminUser) => {
    const isLocked = target.status === 'LOCKED'
    const isInactive = target.status === 'INACTIVE'
    const isUnlocking = isLocked || isInactive
    const actionLabel = isLocked ? 'Mở khóa' : isInactive ? 'Kích hoạt' : 'Khóa'

    if (!canManageUser(target, actorIsPrivileged)) {
      showError('Chỉ ADMIN/OWNER được thao tác tài khoản quản trị')
      return
    }
    if (!isUnlocking && target.id === currentUserId) {
      showError('Bạn không thể tự khóa tài khoản đang đăng nhập')
      return
    }

    modal.confirm({
      title: `${actionLabel} tài khoản "${target.fullName}"?`,
      icon: isUnlocking ? <UnlockOutlined /> : <ExclamationCircleOutlined />,
      content: isUnlocking
        ? 'Tài khoản sẽ có thể đăng nhập lại bình thường. Hệ thống sẽ gửi email thông báo cho người dùng.'
        : 'Người dùng sẽ bị đăng xuất khỏi mọi phiên đang hoạt động và không thể đăng nhập cho đến khi được mở khóa.',
      okText: actionLabel,
      cancelText: 'Hủy',
      okButtonProps: { danger: !isUnlocking },
      onOk: async () => {
        try {
          const response = isUnlocking
            ? await adminUserService.unlock(target.id)
            : await adminUserService.lock(target.id)
          showSuccess(response.data.message)
          onReload()
        } catch (error) {
          showError(getErrorMessage(error))
        }
      }
    })
  }

  const handleDeactivate = (target: AdminUser) => {
    if (!canManageUser(target, actorIsPrivileged)) {
      showError('Chỉ ADMIN/OWNER được thao tác tài khoản quản trị')
      return
    }
    if (target.id === currentUserId) {
      showError('Bạn không thể vô hiệu hoá tài khoản đang đăng nhập')
      return
    }
    if (target.status === 'INACTIVE') return

    modal.confirm({
      title: `Vô hiệu hoá tài khoản "${target.fullName}"?`,
      icon: <DeleteOutlined />,
      content:
        'Tài khoản sẽ bị đăng xuất khỏi mọi phiên đang hoạt động và không thể đăng nhập. Dữ liệu vẫn được giữ lại và có thể kích hoạt lại sau.',
      okText: 'Vô hiệu hoá',
      cancelText: 'Hủy',
      okButtonProps: { danger: true },
      onOk: async () => {
        try {
          const response = await adminUserService.deactivate(target.id)
          showSuccess(response.data.message)
          onReload()
        } catch (error) {
          showError(getErrorMessage(error))
        }
      }
    })
  }

  return {
    isFormOpen,
    editingUser,
    openCreateModal,
    openEditModal,
    closeFormModal,
    handleCreate,
    handleUpdate,
    handleToggleLock,
    handleDeactivate
  }
}

export default useAdminUserActions
