import http from '@/shared/services/http.service'
import type { ApiResponse, SpringPage } from '@/shared/types/http.type'
import type {
  AdminUser,
  AdminUserListParams,
  CreateAdminUserRequest,
  EmployeeLinkOption,
  UpdateAdminUserRequest
} from '@/shared/types/admin-user.type'

const adminUserService = {
  // GET /admin/users?page&size&search&status&role – page của Spring bắt đầu từ 0
  getList: (params: AdminUserListParams) => http.get<ApiResponse<SpringPage<AdminUser>>>('/admin/users', { params }),

  // GET /admin/users/linkable-employees – hồ sơ chưa có tài khoản (kèm userId đã liên kết nếu có)
  getLinkableEmployees: () => http.get<ApiResponse<EmployeeLinkOption[]>>('/admin/users/linkable-employees'),

  // POST /admin/users – backend tự gửi email chứa mật khẩu cho tài khoản mới
  create: (payload: CreateAdminUserRequest) => http.post<ApiResponse<AdminUser>>('/admin/users', payload),

  // PUT /admin/users/{userId} – chỉ họ tên, số điện thoại và vai trò
  update: (userId: number, payload: UpdateAdminUserRequest) =>
    http.put<ApiResponse<AdminUser>>(`/admin/users/${userId}`, payload),

  // POST /admin/users/lock/{userId} – thu hồi refresh token của tài khoản bị khóa
  lock: (userId: number) => http.post<ApiResponse<null>>(`/admin/users/lock/${userId}`),

  // POST /admin/users/unlock/{userId}
  unlock: (userId: number) => http.post<ApiResponse<null>>(`/admin/users/unlock/${userId}`),

  // POST /admin/users/deactivate/{userId} – soft delete: chuyển INACTIVE và thu hồi refresh token
  deactivate: (userId: number) => http.post<ApiResponse<null>>(`/admin/users/deactivate/${userId}`)
}

export default adminUserService
