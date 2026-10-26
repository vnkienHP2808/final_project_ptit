import http from '@/shared/services/http.service'
import type { ApiResponse } from '@/shared/types/http.type'
import type {
  ChangePasswordRequest,
  LoginRequest,
  LoginResponse,
  LogoutRequest,
  RefreshRequest,
  RefreshResponse
} from '@/shared/types/auth.type'

const authService = {
  // POST /auth/login – ai cũng gọi được, trả đủ token và thông tin người dùng
  login: (payload: LoginRequest) => http.post<ApiResponse<LoginResponse>>('/auth/login', payload),

  // POST /auth/refresh – cấp cặp token mới (rotation)
  refresh: (payload: RefreshRequest) => http.post<ApiResponse<RefreshResponse>>('/auth/refresh', payload),

  // POST /auth/logout – thu hồi refresh token của session hiện tại, cần đăng nhập
  logout: (payload: LogoutRequest) => http.post<ApiResponse<void>>('/auth/logout', payload),

  // POST /auth/change-password – đổi mật khẩu của chính mình, cần đăng nhập
  changePassword: (payload: ChangePasswordRequest) => http.post<ApiResponse<void>>('/auth/change-password', payload)
}

export default authService
