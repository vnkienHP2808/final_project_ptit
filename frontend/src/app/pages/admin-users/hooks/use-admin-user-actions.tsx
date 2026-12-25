import { useState } from 'react'
import { useConfirm } from '@/shared/design-system'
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
  const confirm = useConfirm()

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

  const handleToggleLock = async (target: AdminUser) => {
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

    // Hỏi xác nhận bằng hộp thoại của design system; bấm Hủy, Esc hoặc ra ngoài thì không làm gì
    const isConfirmed = await confirm({
      title: `${actionLabel} tài khoản "${target.fullName}"?`,
      description: isUnlocking
        ? 'Tài khoản sẽ có thể đăng nhập lại bình thường. Hệ thống sẽ gửi email thông báo cho người dùng.'
        : 'Người dùng sẽ bị đăng xuất khỏi mọi phiên đang hoạt động và không thể đăng nhập cho đến khi được mở khóa.',
      confirmText: actionLabel,
      cancelText: 'Hủy',
      // Khóa là thao tác nguy hiểm (nút đỏ như okButtonProps.danger cũ); mở khóa và kích hoạt thì không
      tone: isUnlocking ? 'info' : 'danger'
    })
    if (!isConfirmed) return

    try {
      const response = isUnlocking ? await adminUserService.unlock(target.id) : await adminUserService.lock(target.id)
      showSuccess(response.data.message)
      onReload()
    } catch (error) {
      showError(getErrorMessage(error))
    }
  }

  const handleDeactivate = async (target: AdminUser) => {
    if (!canManageUser(target, actorIsPrivileged)) {
      showError('Chỉ ADMIN/OWNER được thao tác tài khoản quản trị')
      return
    }
    if (target.id === currentUserId) {
      showError('Bạn không thể vô hiệu hoá tài khoản đang đăng nhập')
      return
    }
    if (target.status === 'INACTIVE') return

    const isConfirmed = await confirm({
      title: `Vô hiệu hoá tài khoản "${target.fullName}"?`,
      description:
        'Tài khoản sẽ bị đăng xuất khỏi mọi phiên đang hoạt động và không thể đăng nhập. Dữ liệu vẫn được giữ lại và có thể kích hoạt lại sau.',
      confirmText: 'Vô hiệu hoá',
      cancelText: 'Hủy',
      tone: 'danger'
    })
    if (!isConfirmed) return

    try {
      const response = await adminUserService.deactivate(target.id)
      showSuccess(response.data.message)
      onReload()
    } catch (error) {
      showError(getErrorMessage(error))
    }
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
