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
  // Liên kết hồ sơ nhân viên chưa có tài khoản (optional)
  employeeId?: number | null
}

// Backend chỉ nhận fullname, phone, roles và employeeId; username/email/password không đổi qua API này
interface UpdateAdminUserRequest {
  fullname?: string
  phone?: string | null
  roles?: RoleCode[]
  // Gắn tài khoản với hồ sơ nhân viên (optional)
  employeeId?: number | null
  /** Bỏ liên kết hiện tại; employeeId=null một mình vẫn có nghĩa giữ nguyên. */
  unlinkEmployee?: boolean
}

// Hồ sơ nhân viên dùng cho picker liên kết tài khoản
interface EmployeeLinkOption {
  id: number
  code: string
  fullName: string
  email: string | null
  userId: number | null
}

export type {
  UserStatus,
  AdminUser,
  AdminUserListParams,
  CreateAdminUserRequest,
  UpdateAdminUserRequest,
  EmployeeLinkOption
}
