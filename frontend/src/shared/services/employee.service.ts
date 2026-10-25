import http from '@/shared/services/http.service'
import type { ApiResponse, SpringPage } from '@/shared/types/http.type'
import type {
  CreateEmployeeRequest,
  Employee,
  EmployeeListParams,
  UpdateEmployeeRequest
} from '@/shared/types/employee.type'

export interface LinkUserResult {
  username: string
  // true khi liên kết lại vào tài khoản cũ đã bị gỡ trước đó
  reused: boolean
}

const employeeService = {
  getList: (params: EmployeeListParams) => http.get<ApiResponse<SpringPage<Employee>>>('/employees', { params }),

  // Hồ sơ gửi JSON thuần; file hợp đồng/ảnh tải lên bằng endpoint multipart riêng.
  create: (payload: CreateEmployeeRequest) => http.post<ApiResponse<Employee>>('/employees', payload),

  update: (id: number, payload: UpdateEmployeeRequest) => http.put<ApiResponse<Employee>>(`/employees/${id}`, payload),

  delete: (id: number) => http.delete<ApiResponse<null>>(`/employees/${id}`),

  replaceContract: (id: number, file: File) => {
    const formData = new FormData()
    formData.append('file', file)
    return http.put<ApiResponse<Employee>>(`/employees/${id}/contract`, formData)
  },

  replacePhoto: (id: number, file: File) => {
    const formData = new FormData()
    formData.append('file', file)
    return http.put<ApiResponse<Employee>>(`/employees/${id}/photo`, formData)
  },

  linkUser: (id: number, roleCodes: string[]) =>
    http.post<ApiResponse<LinkUserResult>>(`/employees/${id}/link-user`, { roleCodes }),

  unlink: (id: number) => http.post<ApiResponse<null>>(`/employees/${id}/unlink`)
}

export default employeeService
