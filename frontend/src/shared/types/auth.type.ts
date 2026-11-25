// Mã vai trò theo bảng roles trong db/init.sql
type RoleCode =
  | 'ADMIN'
  | 'OWNER'
  | 'HR_STAFF'
  | 'WAREHOUSE_STAFF'
  | 'SALES_STAFF'
  | 'ACCOUNTANT'
  // Người duyệt kho luật và câu trả lời thuế (db/migrations/002_ai_inputs.sql)
  | 'TAX_REVIEWER'

interface LoginRequest {
  username: string
  password: string
}

// Khớp với record LoginResponse của backend (POST /auth/login)
interface LoginResponse {
  accessToken: string
  refreshToken: string
  tokenType: string
  expiresIn: number
  userId: number
  username: string
  fullName: string
  phone: string
  email: string
  roles: RoleCode[]
}

interface RefreshRequest {
  refreshToken: string
}

interface RefreshResponse {
  accessToken: string
  refreshToken: string
}

interface LogoutRequest {
  refreshToken: string
}

interface ChangePasswordRequest {
  oldPassword: string
  newPassword: string
  confirmPassword: string
}

// Thông tin người dùng đã đăng nhập, lưu cùng token trong storage
interface CurrentUser {
  userId: number
  username: string
  fullName: string
  phone: string
  email: string
  roles: RoleCode[]
}

export type {
  RoleCode,
  LoginRequest,
  LoginResponse,
  RefreshRequest,
  RefreshResponse,
  LogoutRequest,
  ChangePasswordRequest,
  CurrentUser
}
