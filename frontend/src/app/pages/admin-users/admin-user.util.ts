import type { AdminUser } from '@/shared/types/admin-user.type'
import type { RoleCode } from '@/shared/types/auth.type'
import { PRIVILEGED_ROLES } from './admin-user.constant'

const isPrivilegedRole = (role: RoleCode) => PRIVILEGED_ROLES.includes(role)

const hasPrivilegedRole = (roles: RoleCode[]) => roles.some(isPrivilegedRole)

// HR_STAFF không được sửa/khóa tài khoản có vai trò quản trị
const canManageUser = (target: AdminUser, actorIsPrivileged: boolean) =>
  actorIsPrivileged || !hasPrivilegedRole(target.roles)

export { isPrivilegedRole, hasPrivilegedRole, canManageUser }
