import dayjs from 'dayjs'
import type { AdminUser } from '@/shared/types/admin-user.type'
import type { RoleCode } from '@/shared/types/auth.type'
import { PRIVILEGED_ROLES } from './admin-user.constant'

const AVATAR_COLORS = ['#2563eb', '#4f46e5', '#0891b2', '#7c3aed', '#db2777', '#ea580c', '#059669', '#475569']

// Lấy chữ cái đầu của họ và tên đệm cuối để avatar gọn mà vẫn dễ nhận ra
const getInitials = (fullName: string) => {
  const words = fullName.trim().split(/\s+/).filter(Boolean)
  if (words.length === 0) return '?'
  if (words.length === 1) return words[0].slice(0, 2).toUpperCase()
  return `${words[0].charAt(0)}${words[words.length - 1].charAt(0)}`.toUpperCase()
}

const getAvatarColor = (id: number) => AVATAR_COLORS[Math.abs(id) % AVATAR_COLORS.length]

const formatUserDate = (value?: string | null) => (value ? dayjs(value).format('DD/MM/YYYY') : '—')

const isPrivilegedRole = (role: RoleCode) => PRIVILEGED_ROLES.includes(role)

const hasPrivilegedRole = (roles: RoleCode[]) => roles.some(isPrivilegedRole)

// HR_STAFF không được sửa/khóa tài khoản có vai trò quản trị
const canManageUser = (target: AdminUser, actorIsPrivileged: boolean) =>
  actorIsPrivileged || !hasPrivilegedRole(target.roles)

export { getInitials, getAvatarColor, formatUserDate, isPrivilegedRole, hasPrivilegedRole, canManageUser }
