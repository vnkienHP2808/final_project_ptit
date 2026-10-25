import type { RoleCode } from '@/shared/types/auth.type'

// Khớp với UserStatus trong 16-admin-users.yaml
type UserStatus = 'ACTIVE' | 'INACTIVE' | 'LOCKED'

// Khớp với AdminUserResponse; fullName là camelCase ở response dù request dùng fullname
interface AdminUser {
  id: number
  fullName: string
  username: string
  email: string
  phone: string | null
  status: UserStatus
  roles: RoleCode[]
  createdAt: string
}

interface AdminUserListParams {
  page: number
  size: number
  search?: string
  status?: UserStatus
  role?: RoleCode
  includeInactive?: boolean
}

interface CreateAdminUserRequest {
  fullname: string
  username: string
  password: string
  email: string
  phone?: string | null
  roles: RoleCode[]
  // Liên kết hồ sơ nhân viên chưa có tài khoản, hiện màn hình quản trị chưa dùng tới
  employeeId?: number | null
}

// Backend chỉ nhận fullname, phone và roles; username/email/password không đổi qua API này
interface UpdateAdminUserRequest {
  fullname?: string
  phone?: string | null
  roles?: RoleCode[]
}

export type { UserStatus, AdminUser, AdminUserListParams, CreateAdminUserRequest, UpdateAdminUserRequest }
